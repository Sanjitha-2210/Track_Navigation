"""Open-Meteo Weather Forecast API integration service (non-commercial CC BY 4.0)."""
from contextlib import contextmanager
import logging
import math
import threading
import time
from datetime import datetime, timezone
from typing import Any, Iterator
from zoneinfo import ZoneInfo

import requests
from django.conf import settings
from django.core.cache import cache
from rest_framework import status

logger = logging.getLogger("weather.open_meteo")

_INFLIGHT_GUARD = threading.Lock()
_INFLIGHT_LOCKS: dict[str, threading.Lock] = {}
_INFLIGHT_REFS: dict[str, int] = {}


@contextmanager
def _single_flight_lock(key: str) -> Iterator[None]:
    """Serialize concurrent cache-miss fetches for the same key without leaking locks."""
    with _INFLIGHT_GUARD:
        lock = _INFLIGHT_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _INFLIGHT_LOCKS[key] = lock
            _INFLIGHT_REFS[key] = 0
        _INFLIGHT_REFS[key] += 1

    lock.acquire()
    try:
        yield
    finally:
        lock.release()
        with _INFLIGHT_GUARD:
            remaining = _INFLIGHT_REFS.get(key, 1) - 1
            if remaining <= 0:
                _INFLIGHT_REFS.pop(key, None)
                _INFLIGHT_LOCKS.pop(key, None)
            else:
                _INFLIGHT_REFS[key] = remaining

MAX_ETA_MATCH_DIFF_SECONDS = 5400  # 1.5 hours
RETRYABLE_STATUS_CODES = {500, 502, 503, 504}
RATE_LIMIT_COOLDOWN_KEY = "routewise:openmeteo:rate_limit_cooldown"
RATE_LIMIT_COOLDOWN_SECONDS = 60

HOURLY_VARIABLE_LIST = [
    "temperature_2m",
    "precipitation_probability",
    "precipitation",
    "rain",
    "snowfall",
    "weather_code",
    "visibility",
    "wind_speed_10m",
    "wind_gusts_10m",
    "cape",
]
HOURLY_VARIABLES = ",".join(HOURLY_VARIABLE_LIST)

CURRENT_VARIABLE_LIST = [
    "temperature_2m",
    "precipitation",
    "rain",
    "weather_code",
    "wind_speed_10m",
    "wind_gusts_10m",
]
CURRENT_VARIABLES = ",".join(CURRENT_VARIABLE_LIST)


def _estimate_provider_api_calls(
    num_coordinates: int,
    num_variables: int,
    forecast_days: int,
    attempts: int = 1,
) -> int:
    """Estimate Open-Meteo weighted API-call cost (locations * variable/day multipliers * attempts)."""
    if num_coordinates <= 0 or attempts <= 0:
        return 0
    var_multiplier = max(1, math.ceil(max(1, num_variables) / 10))
    day_multiplier = max(1, math.ceil(max(1, forecast_days) / 7))
    return num_coordinates * var_multiplier * day_multiplier * attempts


def _log_open_meteo_telemetry(
    *,
    operation: str,
    cache_status: str,
    cache_hits: int,
    cache_misses: int,
    num_coordinates: int,
    num_variables: int,
    forecast_days: int,
    attempts: int,
    http_status: int | str,
) -> None:
    """Emit structured, non-sensitive telemetry for Open-Meteo request auditing."""
    estimated_calls = _estimate_provider_api_calls(
        num_coordinates=num_coordinates,
        num_variables=num_variables,
        forecast_days=forecast_days,
        attempts=attempts,
    )
    log_fn = logger.warning if (isinstance(http_status, int) and http_status >= 400) or http_status in {"timeout", "request_error", "rate_limit_cooldown"} else logger.info
    log_fn(
        "open_meteo_telemetry timestamp=%s operation=%s cache=%s cache_hits=%d cache_misses=%d "
        "coordinates=%d variables=%d forecast_days=%d attempts=%d http_status=%s estimated_api_calls=%d",
        datetime.now(timezone.utc).isoformat(),
        operation,
        cache_status,
        cache_hits,
        cache_misses,
        num_coordinates,
        num_variables,
        forecast_days,
        attempts,
        http_status,
        estimated_calls,
    )


class WeatherServiceError(Exception):
    """Base error raised when weather retrieval fails safely."""

    def __init__(self, code: str, message: str, http_status: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class WeatherValidationError(WeatherServiceError):
    def __init__(self, message: str) -> None:
        super().__init__(
            code="invalid_coordinates",
            message=message,
            http_status=status.HTTP_400_BAD_REQUEST,
        )


class WeatherTimeoutError(WeatherServiceError):
    def __init__(self) -> None:
        super().__init__(
            code="weather_timeout",
            message="Weather forecast service timed out. Please retry.",
            http_status=status.HTTP_504_GATEWAY_TIMEOUT,
        )


class WeatherRateLimitError(WeatherServiceError):
    def __init__(self) -> None:
        super().__init__(
            code="weather_rate_limited",
            message="Open-Meteo rate limit reached. Please wait ~1 minute and click Retry.",
            http_status=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class WeatherProviderError(WeatherServiceError):
    def __init__(
        self, message: str = "Weather forecast service is currently unavailable."
    ) -> None:
        super().__init__(
            code="weather_provider_error",
            message=message,
            http_status=status.HTTP_502_BAD_GATEWAY,
        )


def validate_coordinates(lat: Any, lng: Any) -> tuple[float, float]:
    """Validate latitude (-90..90) and longitude (-180..180) are finite numbers."""
    if isinstance(lat, bool) or isinstance(lng, bool):
        raise WeatherValidationError("Coordinates must be numeric.")
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError) as exc:
        raise WeatherValidationError("Coordinates must be valid numbers.") from exc

    if not (
        math.isfinite(lat_f)
        and math.isfinite(lng_f)
        and -90.0 <= lat_f <= 90.0
        and -180.0 <= lng_f <= 180.0
    ):
        raise WeatherValidationError(
            "Latitude must be between -90 and 90 and longitude between -180 and 180."
        )
    return lat_f, lng_f


def _match_nearest_hour_index(
    times: list[str], target_dt_utc: datetime, response_tz: ZoneInfo
) -> int:
    if not times:
        raise WeatherProviderError("Weather provider returned no hourly timestamps.")

    best_idx = -1
    best_diff = float("inf")
    for idx, t_str in enumerate(times):
        try:
            dt = datetime.fromisoformat(t_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=response_tz)
            dt_utc = dt.astimezone(timezone.utc)
        except ValueError:
            continue
        diff = abs((dt_utc - target_dt_utc).total_seconds())
        if diff < best_diff:
            best_diff = diff
            best_idx = idx

    if best_idx < 0 or best_diff > MAX_ETA_MATCH_DIFF_SECONDS:
        raise WeatherProviderError(
            "Weather forecast is unavailable for the selected departure window."
        )
    return best_idx


def _require_val(hourly: dict[str, Any], key: str, idx: int) -> float:
    arr = hourly.get(key)
    if not isinstance(arr, list) or not (0 <= idx < len(arr)) or arr[idx] is None:
        raise WeatherProviderError(
            f"Weather provider returned incomplete '{key}' forecast data."
        )
    try:
        return float(arr[idx])
    except (TypeError, ValueError) as exc:
        raise WeatherProviderError(
            f"Weather provider returned invalid '{key}' forecast value."
        ) from exc


def _optional_val(hourly: dict[str, Any], key: str, idx: int) -> float | None:
    arr = hourly.get(key)
    if isinstance(arr, list) and 0 <= idx < len(arr) and arr[idx] is not None:
        try:
            return float(arr[idx])
        except (TypeError, ValueError):
            return None
    return None


def _extract_weather_at_index(hourly: dict[str, Any], idx: int) -> dict[str, Any]:
    """Extract required hourly variables in metric and normalized imperial units."""
    wind_kmh = _require_val(hourly, "wind_speed_10m", idx)
    gust_kmh = _optional_val(hourly, "wind_gusts_10m", idx)
    effective_gust_kmh = gust_kmh if gust_kmh is not None else wind_kmh

    rain_mm = _optional_val(hourly, "rain", idx)
    precip_mm = _optional_val(hourly, "precipitation", idx)
    if rain_mm is None:
        rain_mm = _require_val(hourly, "precipitation", idx)
    effective_precip_mm = precip_mm if precip_mm is not None else rain_mm

    snow_cm = _optional_val(hourly, "snowfall", idx)
    if snow_cm is None:
        snow_cm = 0.0

    temp_c = _require_val(hourly, "temperature_2m", idx)
    precip_prob = _optional_val(hourly, "precipitation_probability", idx)
    visibility_m = _optional_val(hourly, "visibility", idx)
    cape = _optional_val(hourly, "cape", idx)
    weather_code = int(_optional_val(hourly, "weather_code", idx) or 0)

    return {
        "wind_speed_mph": round(wind_kmh * 0.621371, 1),
        "wind_gusts_mph": round(effective_gust_kmh * 0.621371, 1),
        "rain_in_hr": round(rain_mm / 25.4, 3),
        "snowfall_in_hr": round(snow_cm / 2.54, 3),
        "temperature_f": round((temp_c * 9.0 / 5.0) + 32.0, 1),
        "wind_speed_kmh": round(wind_kmh, 1),
        "wind_gusts_kmh": round(effective_gust_kmh, 1),
        "rain_mm": round(rain_mm, 2),
        "precipitation_mm": round(effective_precip_mm, 2),
        "precipitation_probability": int(precip_prob) if precip_prob is not None else None,
        "temperature_c": round(temp_c, 1),
        "visibility_m": round(visibility_m, 0) if visibility_m is not None else None,
        "cape": round(cape, 1) if cape is not None else None,
        "weather_code": weather_code,
        "provider_used": "open_meteo",
        "fallback_used": False,
        "source_attribution": "Weather data by Open-Meteo.com (CC BY 4.0)",
        "provider_status": "OK",
    }


def _request_open_meteo(
    endpoint: str,
    params: dict[str, Any],
    timeout_seconds: float,
    max_retries: int = 1,
    telemetry: dict[str, Any] | None = None,
) -> Any:
    """Execute Open-Meteo GET request; fail fast on 429 and retry only 5xx/timeouts."""
    meta = telemetry or {}
    operation = str(meta.get("operation", "unknown"))
    cache_status = str(meta.get("cache_status", "MISS"))
    cache_hits = int(meta.get("cache_hits", 0))
    cache_misses = int(meta.get("cache_misses", 0))
    num_coordinates = int(meta.get("num_coordinates", 1))
    num_variables = int(meta.get("num_variables", len(HOURLY_VARIABLE_LIST)))
    forecast_days = int(meta.get("forecast_days", 7))

    if cache.get(RATE_LIMIT_COOLDOWN_KEY):
        _log_open_meteo_telemetry(
            operation=operation,
            cache_status=cache_status,
            cache_hits=cache_hits,
            cache_misses=cache_misses,
            num_coordinates=num_coordinates,
            num_variables=num_variables,
            forecast_days=forecast_days,
            attempts=0,
            http_status="rate_limit_cooldown",
        )
        raise WeatherRateLimitError()

    last_exc: Exception | None = None
    attempts = 0
    http_status: int | str = "unknown"

    try:
        for attempt in range(max_retries + 1):
            attempts = attempt + 1
            try:
                response = requests.get(
                    endpoint,
                    params=params,
                    headers={"Accept": "application/json"},
                    timeout=(4.0, timeout_seconds),
                )
            except requests.Timeout as exc:
                last_exc = exc
                http_status = "timeout"
                if attempt < max_retries:
                    time.sleep(0.3 * (attempt + 1))
                    continue
                raise WeatherTimeoutError() from exc
            except requests.RequestException as exc:
                last_exc = exc
                http_status = "request_error"
                if attempt < max_retries:
                    time.sleep(0.3 * (attempt + 1))
                    continue
                raise WeatherProviderError() from exc

            http_status = response.status_code

            if response.status_code == 429:
                logger.warning("Open-Meteo returned 429; activating %ss cooldown.", RATE_LIMIT_COOLDOWN_SECONDS)
                cache.set(RATE_LIMIT_COOLDOWN_KEY, True, timeout=RATE_LIMIT_COOLDOWN_SECONDS)
                raise WeatherRateLimitError()

            if response.status_code in RETRYABLE_STATUS_CODES and attempt < max_retries:
                logger.warning("Open-Meteo returned transient status %s; retrying.", response.status_code)
                time.sleep(0.4 * (attempt + 1))
                continue

            if response.status_code >= 400:
                raise WeatherProviderError(
                    f"Weather provider returned status {response.status_code}."
                )

            try:
                return response.json()
            except ValueError as exc:
                raise WeatherProviderError("Weather provider returned invalid JSON.") from exc

        raise WeatherProviderError() from last_exc
    finally:
        _log_open_meteo_telemetry(
            operation=operation,
            cache_status=cache_status,
            cache_hits=cache_hits,
            cache_misses=cache_misses,
            num_coordinates=num_coordinates,
            num_variables=num_variables,
            forecast_days=forecast_days,
            attempts=attempts,
            http_status=http_status,
        )


def fetch_point_forecast(
    latitude: float,
    longitude: float,
    timezone_name: str | None = None,
    forecast_days: int | None = None,
) -> dict[str, Any]:
    """Fetch Open-Meteo forecast for a single coordinate pair with caching."""
    lat_f, lng_f = validate_coordinates(latitude, longitude)
    tz_str = timezone_name or getattr(settings, "OPEN_METEO_DEFAULT_TIMEZONE", "Asia/Kolkata")
    model = getattr(settings, "OPEN_METEO_MODEL", "best_match")
    days = int(forecast_days or getattr(settings, "OPEN_METEO_FORECAST_DAYS", 7))
    days = max(1, min(16, days))

    grid_lat, grid_lng = round(lat_f, 2), round(lng_f, 2)
    cache_key = f"routewise:openmeteo:pt:{grid_lat},{grid_lng}:{tz_str}:{days}:{model}"
    cache_ttl = int(getattr(settings, "OPEN_METEO_CACHE_TTL_SECONDS", 900))

    num_vars = len(HOURLY_VARIABLE_LIST) + len(CURRENT_VARIABLE_LIST)
    cached = cache.get(cache_key)
    if isinstance(cached, dict):
        _log_open_meteo_telemetry(
            operation="point_forecast",
            cache_status="HIT",
            cache_hits=1,
            cache_misses=0,
            num_coordinates=1,
            num_variables=num_vars,
            forecast_days=days,
            attempts=0,
            http_status="CACHED",
        )
        return cached

    with _single_flight_lock(cache_key):
        cached = cache.get(cache_key)
        if isinstance(cached, dict):
            _log_open_meteo_telemetry(
                operation="point_forecast",
                cache_status="HIT",
                cache_hits=1,
                cache_misses=0,
                num_coordinates=1,
                num_variables=num_vars,
                forecast_days=days,
                attempts=0,
                http_status="CACHED",
            )
            return cached

        base_url = getattr(
            settings, "OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1"
        ).rstrip("/")
        timeout_seconds = float(getattr(settings, "OPEN_METEO_TIMEOUT_SECONDS", 12.0))

        payload = _request_open_meteo(
            endpoint=f"{base_url}/forecast",
            params={
                "latitude": grid_lat,
                "longitude": grid_lng,
                "hourly": HOURLY_VARIABLES,
                "current": CURRENT_VARIABLES,
                "models": model,
                "forecast_days": days,
                "timezone": tz_str,
            },
            timeout_seconds=timeout_seconds,
            telemetry={
                "operation": "point_forecast",
                "cache_status": "MISS",
                "cache_hits": 0,
                "cache_misses": 1,
                "num_coordinates": 1,
                "num_variables": num_vars,
                "forecast_days": days,
            },
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("hourly"), dict):
            raise WeatherProviderError("Weather provider returned an unexpected structure.")

        cache.set(cache_key, payload, timeout=cache_ttl)
        return payload


def fetch_forecasts_for_checkpoints(
    checkpoints: list[dict[str, Any]],
    timezone_name: str | None = None,
    forecast_days: int | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch Open-Meteo forecasts for checkpoints using per-checkpoint caching & batching."""
    if not checkpoints:
        return [], []

    validated_coords = [
        validate_coordinates(cp.get("latitude"), cp.get("longitude"))
        for cp in checkpoints
    ]

    tz_str = timezone_name or getattr(settings, "OPEN_METEO_DEFAULT_TIMEZONE", "Asia/Kolkata")
    response_tz = ZoneInfo(tz_str)
    model = getattr(settings, "OPEN_METEO_MODEL", "best_match")

    max_eta_utc = max(
        datetime.fromisoformat(cp["eta_datetime"]).astimezone(timezone.utc)
        for cp in checkpoints
    )
    days_ahead = max(1, int(math.ceil((max_eta_utc - datetime.now(timezone.utc)).total_seconds() / 86400.0)) + 1)
    default_days = int(getattr(settings, "OPEN_METEO_FORECAST_DAYS", 7))
    days = int(forecast_days or min(default_days, max(3, days_ahead)))
    days = max(1, min(16, days))
    cache_ttl = int(getattr(settings, "OPEN_METEO_CACHE_TTL_SECONDS", 900))

    # Deduplicate coordinates on a 0.01° (~1.1 km) grid and check per-checkpoint cache
    unique_coords: list[tuple[float, float]] = []
    coord_to_unique_idx: dict[tuple[float, float], int] = {}
    cp_unique_indices: list[int] = []

    for lat, lng in validated_coords:
        grid_key = (round(lat, 2), round(lng, 2))
        if grid_key not in coord_to_unique_idx:
            coord_to_unique_idx[grid_key] = len(unique_coords)
            unique_coords.append(grid_key)
        cp_unique_indices.append(coord_to_unique_idx[grid_key])

    unique_items: list[dict[str, Any] | None] = [None] * len(unique_coords)
    missing_indices: list[int] = []

    for idx, (g_lat, g_lng) in enumerate(unique_coords):
        cp_cache_key = f"routewise:openmeteo:cp:{g_lat},{g_lng}:{tz_str}:{days}:{model}"
        cached_item = cache.get(cp_cache_key)
        if isinstance(cached_item, dict):
            unique_items[idx] = cached_item
        else:
            missing_indices.append(idx)

    cache_hits = len(unique_coords) - len(missing_indices)
    num_vars = len(HOURLY_VARIABLE_LIST)

    if missing_indices:
        single_flight_key = f"cp_batch:{tz_str}:{days}:{model}"
        with _single_flight_lock(single_flight_key):
            # Re-check cache inside single-flight lock so concurrent callers reuse populated coordinates
            still_missing: list[int] = []
            for idx in missing_indices:
                g_lat, g_lng = unique_coords[idx]
                cp_cache_key = f"routewise:openmeteo:cp:{g_lat},{g_lng}:{tz_str}:{days}:{model}"
                cached_item = cache.get(cp_cache_key)
                if isinstance(cached_item, dict):
                    unique_items[idx] = cached_item
                else:
                    still_missing.append(idx)

            cache_hits = len(unique_coords) - len(still_missing)
            cache_misses = len(still_missing)

            if still_missing:
                cache_status = "PARTIAL_HIT" if cache_hits > 0 else "MISS"
                lats = ",".join(str(unique_coords[i][0]) for i in still_missing)
                lngs = ",".join(str(unique_coords[i][1]) for i in still_missing)

                base_url = getattr(
                    settings, "OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1"
                ).rstrip("/")
                timeout_seconds = float(getattr(settings, "OPEN_METEO_TIMEOUT_SECONDS", 12.0))

                payload = _request_open_meteo(
                    endpoint=f"{base_url}/forecast",
                    params={
                        "latitude": lats,
                        "longitude": lngs,
                        "hourly": HOURLY_VARIABLES,
                        "models": model,
                        "forecast_days": days,
                        "timezone": tz_str,
                    },
                    timeout_seconds=timeout_seconds,
                    telemetry={
                        "operation": "checkpoint_batch",
                        "cache_status": cache_status,
                        "cache_hits": cache_hits,
                        "cache_misses": cache_misses,
                        "num_coordinates": len(still_missing),
                        "num_variables": num_vars,
                        "forecast_days": days,
                    },
                )

                if isinstance(payload, dict):
                    fetched_items = [payload]
                elif isinstance(payload, list):
                    fetched_items = payload
                else:
                    raise WeatherProviderError("Weather provider returned an unexpected structure.")

                if len(fetched_items) != len(still_missing):
                    raise WeatherProviderError("Weather forecast count mismatch.")

                for u_idx, item in zip(still_missing, fetched_items):
                    if not isinstance(item, dict):
                        raise WeatherProviderError("Weather provider returned an unexpected item.")
                    unique_items[u_idx] = item
                    g_lat, g_lng = unique_coords[u_idx]
                    cp_cache_key = f"routewise:openmeteo:cp:{g_lat},{g_lng}:{tz_str}:{days}:{model}"
                    cache.set(cp_cache_key, item, timeout=cache_ttl)
            else:
                _log_open_meteo_telemetry(
                    operation="checkpoint_batch",
                    cache_status="HIT",
                    cache_hits=cache_hits,
                    cache_misses=0,
                    num_coordinates=0,
                    num_variables=num_vars,
                    forecast_days=days,
                    attempts=0,
                    http_status="CACHED",
                )
    else:
        _log_open_meteo_telemetry(
            operation="checkpoint_batch",
            cache_status="HIT",
            cache_hits=cache_hits,
            cache_misses=0,
            num_coordinates=0,
            num_variables=num_vars,
            forecast_days=days,
            attempts=0,
            http_status="CACHED",
        )

    items = [unique_items[u_idx] for u_idx in cp_unique_indices]

    matched_weather: list[dict[str, Any]] = []
    for cp, item in zip(checkpoints, items):
        hourly = item.get("hourly") if isinstance(item, dict) else None
        if not isinstance(hourly, dict):
            raise WeatherProviderError("Missing hourly forecast data.")
        times = hourly.get("time") or []
        eta_utc = datetime.fromisoformat(cp["eta_datetime"]).astimezone(timezone.utc)
        idx = _match_nearest_hour_index(times, eta_utc, response_tz)
        matched_weather.append(_extract_weather_at_index(hourly, idx))

    heatmap_hours: list[dict[str, Any]] = []
    first_item = items[0] or {}
    first_times = (first_item.get("hourly") or {}).get("time") or []
    max_hours = min(49, len(first_times))

    for hour_offset in range(max_hours):
        hour_winds: list[float] = []
        hour_rains: list[float] = []
        hour_snows: list[float] = []
        hour_temps: list[float] = []

        try:
            for item in items:
                hourly = (item or {}).get("hourly") or {}
                w = _extract_weather_at_index(hourly, hour_offset)
                hour_winds.append(w["wind_speed_mph"])
                hour_rains.append(w["rain_in_hr"])
                hour_snows.append(w["snowfall_in_hr"])
                hour_temps.append(w["temperature_f"])
        except WeatherProviderError:
            break

        heatmap_hours.append(
            {
                "hour_offset": hour_offset,
                "timestamp_utc": first_times[hour_offset],
                "max_wind_gusts_mph": round(max(hour_winds), 1),
                "max_rain_in_hr": round(max(hour_rains), 3),
                "max_snowfall_in_hr": round(max(hour_snows), 3),
                "avg_temp_f": round(sum(hour_temps) / len(hour_temps), 1),
            }
        )

    return matched_weather, heatmap_hours
