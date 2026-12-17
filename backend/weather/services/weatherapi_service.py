"""WeatherAPI.com fallback client with caching, single-flight locking, and unit normalization."""
from contextlib import contextmanager
import logging
import math
import threading
import time
from datetime import datetime, timezone
from typing import Any, Iterator

import requests
from django.conf import settings
from django.core.cache import cache
from rest_framework import status

from weather.services.open_meteo_service import (
    MAX_ETA_MATCH_DIFF_SECONDS,
    WeatherProviderError,
    WeatherRateLimitError,
    WeatherServiceError,
    WeatherTimeoutError,
    validate_coordinates,
)

logger = logging.getLogger("weather.weatherapi")

WEATHERAPI_ATTRIBUTION = "Powered by WeatherAPI.com"
WEATHERAPI_RATE_LIMIT_KEY = "routewise:weatherapi:rate_limit_cooldown"
WEATHERAPI_COOLDOWN_SECONDS = 60
RETRYABLE_STATUS_CODES = {500, 502, 503, 504}
AUTH_ERROR_CODES = {1002, 2006, 2008, 2009}
QUOTA_ERROR_CODES = {2007}

_INFLIGHT_GUARD = threading.Lock()
_INFLIGHT_LOCKS: dict[str, threading.Lock] = {}
_INFLIGHT_REFS: dict[str, int] = {}


@contextmanager
def _single_flight_lock(key: str) -> Iterator[None]:
    """Serialize concurrent WeatherAPI fetches for the same coordinate key."""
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


class WeatherAPIAuthError(WeatherServiceError):
    """Raised when WeatherAPI credentials are missing or invalid."""

    def __init__(self, message: str = "WeatherAPI credentials are missing or invalid.") -> None:
        super().__init__(
            code="weatherapi_auth_error",
            message=message,
            http_status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


def _request_weatherapi_forecast(
    lat: float, lng: float, days: int, max_retries: int = 1
) -> dict[str, Any]:
    """Call WeatherAPI forecast.json for a single grid coordinate."""
    api_key = getattr(settings, "WEATHERAPI_API_KEY", "").strip()
    if not api_key:
        raise WeatherAPIAuthError("WEATHERAPI_API_KEY is not configured on the server.")

    if cache.get(WEATHERAPI_RATE_LIMIT_KEY):
        raise WeatherRateLimitError()

    base_url = getattr(
        settings, "WEATHERAPI_BASE_URL", "https://api.weatherapi.com/v1"
    ).rstrip("/")
    timeout_seconds = float(getattr(settings, "WEATHERAPI_TIMEOUT_SECONDS", 10.0))

    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            response = requests.get(
                f"{base_url}/forecast.json",
                params={
                    "key": api_key,
                    "q": f"{lat},{lng}",
                    "days": days,
                    "aqi": "no",
                    "alerts": "no",
                },
                headers={"Accept": "application/json"},
                timeout=(4.0, timeout_seconds),
            )
        except requests.Timeout as exc:
            last_exc = exc
            if attempt < max_retries:
                time.sleep(0.3 * (attempt + 1))
                continue
            raise WeatherTimeoutError() from exc
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < max_retries:
                time.sleep(0.3 * (attempt + 1))
                continue
            raise WeatherProviderError("WeatherAPI service is currently unavailable.") from exc

        if response.status_code in (401, 403):
            raise WeatherAPIAuthError("WeatherAPI rejected the configured API key.")

        if response.status_code == 429:
            cache.set(WEATHERAPI_RATE_LIMIT_KEY, True, timeout=WEATHERAPI_COOLDOWN_SECONDS)
            raise WeatherRateLimitError()

        if response.status_code in RETRYABLE_STATUS_CODES and attempt < max_retries:
            logger.warning("WeatherAPI returned status %s; retrying.", response.status_code)
            time.sleep(0.4 * (attempt + 1))
            continue

        try:
            payload = response.json()
        except ValueError as exc:
            raise WeatherProviderError("WeatherAPI returned invalid JSON.") from exc

        if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
            err_code = payload["error"].get("code")
            err_msg = str(payload["error"].get("message") or "WeatherAPI error.")
            if err_code in AUTH_ERROR_CODES:
                raise WeatherAPIAuthError(err_msg)
            if err_code in QUOTA_ERROR_CODES:
                cache.set(WEATHERAPI_RATE_LIMIT_KEY, True, timeout=WEATHERAPI_COOLDOWN_SECONDS)
                raise WeatherRateLimitError()
            raise WeatherProviderError(err_msg)

        if response.status_code >= 400:
            raise WeatherProviderError(f"WeatherAPI returned status {response.status_code}.")

        if not isinstance(payload, dict) or not isinstance(payload.get("forecast"), dict):
            raise WeatherProviderError("WeatherAPI returned an unexpected structure.")

        return payload

    raise WeatherProviderError("WeatherAPI service is currently unavailable.") from last_exc


def _flatten_hourly_entries(payload: dict[str, Any]) -> list[dict[str, Any]]:
    days_list = (payload.get("forecast") or {}).get("forecastday") or []
    hours: list[dict[str, Any]] = []
    for day in days_list:
        if isinstance(day, dict) and isinstance(day.get("hour"), list):
            hours.extend(h for h in day["hour"] if isinstance(h, dict))
    return hours


def _match_nearest_weatherapi_hour(
    hours: list[dict[str, Any]], target_dt_utc: datetime
) -> dict[str, Any]:
    if not hours:
        raise WeatherProviderError("WeatherAPI returned no hourly forecast entries.")

    target_epoch = target_dt_utc.timestamp()
    best_hour: dict[str, Any] | None = None
    best_diff = float("inf")

    for h in hours:
        epoch = h.get("time_epoch")
        if epoch is None:
            t_str = h.get("time")
            if not isinstance(t_str, str):
                continue
            try:
                dt = datetime.fromisoformat(t_str).replace(tzinfo=timezone.utc)
                epoch = dt.timestamp()
            except ValueError:
                continue
        diff = abs(float(epoch) - target_epoch)
        if diff < best_diff:
            best_diff = diff
            best_hour = h

    if best_hour is None or best_diff > MAX_ETA_MATCH_DIFF_SECONDS:
        raise WeatherProviderError(
            "WeatherAPI forecast is unavailable for the selected departure window."
        )
    return best_hour


def normalize_weatherapi_hour(hour_obj: dict[str, Any]) -> dict[str, Any]:
    """Convert a WeatherAPI hourly object into the exact Module 04/06 normalized schema."""
    try:
        temp_c = float(hour_obj["temp_c"])
        wind_kmh = float(hour_obj["wind_kph"])
        precip_mm = float(hour_obj["precip_mm"])
    except (KeyError, TypeError, ValueError) as exc:
        raise WeatherProviderError("WeatherAPI returned incomplete hourly forecast fields.") from exc

    temp_f = float(hour_obj["temp_f"]) if hour_obj.get("temp_f") is not None else (temp_c * 9.0 / 5.0) + 32.0
    wind_mph = float(hour_obj["wind_mph"]) if hour_obj.get("wind_mph") is not None else wind_kmh * 0.621371
    gust_kmh = float(hour_obj["gust_kph"]) if hour_obj.get("gust_kph") is not None else wind_kmh
    gust_mph = float(hour_obj["gust_mph"]) if hour_obj.get("gust_mph") is not None else gust_kmh * 0.621371
    precip_in = float(hour_obj["precip_in"]) if hour_obj.get("precip_in") is not None else precip_mm / 25.4
    snow_cm = float(hour_obj.get("snow_cm") or 0.0)
    vis_km = float(hour_obj["vis_km"]) if hour_obj.get("vis_km") is not None else None
    chance_rain = hour_obj.get("chance_of_rain")
    cond_code = int((hour_obj.get("condition") or {}).get("code") or 0)

    return {
        "wind_speed_mph": round(wind_mph, 1),
        "wind_gusts_mph": round(gust_mph, 1),
        "rain_in_hr": round(precip_in, 3),
        "snowfall_in_hr": round(snow_cm / 2.54, 3),
        "temperature_f": round(temp_f, 1),
        "wind_speed_kmh": round(wind_kmh, 1),
        "wind_gusts_kmh": round(gust_kmh, 1),
        "rain_mm": round(precip_mm, 2),
        "precipitation_mm": round(precip_mm, 2),
        "precipitation_probability": int(chance_rain) if chance_rain is not None else None,
        "temperature_c": round(temp_c, 1),
        "visibility_m": round(vis_km * 1000.0, 0) if vis_km is not None else None,
        "cape": None,
        "weather_code": cond_code,
        "provider_used": "weatherapi",
        "fallback_used": True,
        "forecast_timestamp": str(hour_obj.get("time") or ""),
        "source_attribution": WEATHERAPI_ATTRIBUTION,
        "provider_status": "FALLBACK_OK",
    }


def fetch_weatherapi_forecasts_for_checkpoints(
    checkpoints: list[dict[str, Any]],
    timezone_name: str | None = None,
    forecast_days: int | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch WeatherAPI forecasts for checkpoints with 0.01 deg deduplication, caching, and single-flight."""
    if not checkpoints:
        return [], []

    validated_coords = [
        validate_coordinates(cp.get("latitude"), cp.get("longitude"))
        for cp in checkpoints
    ]
    max_eta_utc = max(
        datetime.fromisoformat(cp["eta_datetime"]).astimezone(timezone.utc)
        for cp in checkpoints
    )
    days_ahead = max(
        1,
        int(math.ceil((max_eta_utc - datetime.now(timezone.utc)).total_seconds() / 86400.0)) + 1,
    )
    default_days = int(getattr(settings, "WEATHERAPI_FORECAST_DAYS", 3))
    days = int(forecast_days or min(14, max(default_days, days_ahead)))
    days = max(1, min(14, days))
    cache_ttl = int(getattr(settings, "WEATHERAPI_CACHE_TTL_SECONDS", 900))

    unique_coords: list[tuple[float, float]] = []
    coord_to_idx: dict[tuple[float, float], int] = {}
    cp_indices: list[int] = []
    for lat, lng in validated_coords:
        key = (round(lat, 2), round(lng, 2))
        if key not in coord_to_idx:
            coord_to_idx[key] = len(unique_coords)
            unique_coords.append(key)
        cp_indices.append(coord_to_idx[key])

    payloads: list[dict[str, Any] | None] = [None] * len(unique_coords)
    for idx, (g_lat, g_lng) in enumerate(unique_coords):
        cp_cache_key = f"routewise:weatherapi:cp:v1:{g_lat},{g_lng}:{days}"
        cached = cache.get(cp_cache_key)
        if isinstance(cached, dict):
            logger.info("weatherapi_telemetry cache=HIT coord=(%s,%s) days=%d", g_lat, g_lng, days)
            payloads[idx] = cached
            continue

        with _single_flight_lock(cp_cache_key):
            cached = cache.get(cp_cache_key)
            if isinstance(cached, dict):
                logger.info("weatherapi_telemetry cache=HIT coord=(%s,%s) days=%d", g_lat, g_lng, days)
                payloads[idx] = cached
            else:
                payload = _request_weatherapi_forecast(g_lat, g_lng, days=days)
                cache.set(cp_cache_key, payload, timeout=cache_ttl)
                logger.info("weatherapi_telemetry cache=MISS coord=(%s,%s) days=%d", g_lat, g_lng, days)
                payloads[idx] = payload

    hourly_lists = [_flatten_hourly_entries(payloads[u_idx] or {}) for u_idx in cp_indices]
    matched_weather: list[dict[str, Any]] = []
    for cp, hours in zip(checkpoints, hourly_lists):
        eta_utc = datetime.fromisoformat(cp["eta_datetime"]).astimezone(timezone.utc)
        best_hour = _match_nearest_weatherapi_hour(hours, eta_utc)
        matched_weather.append(normalize_weatherapi_hour(best_hour))

    heatmap_hours: list[dict[str, Any]] = []
    first_hours = hourly_lists[0] if hourly_lists else []
    max_hours = min(49, len(first_hours))
    for offset in range(max_hours):
        winds, rains, snows, temps = [], [], [], []
        try:
            for hours in hourly_lists:
                w = normalize_weatherapi_hour(hours[offset])
                winds.append(w["wind_speed_mph"])
                rains.append(w["rain_in_hr"])
                snows.append(w["snowfall_in_hr"])
                temps.append(w["temperature_f"])
        except (IndexError, WeatherProviderError):
            break
        heatmap_hours.append(
            {
                "hour_offset": offset,
                "timestamp_utc": str(first_hours[offset].get("time") or ""),
                "max_wind_gusts_mph": round(max(winds), 1),
                "max_rain_in_hr": round(max(rains), 3),
                "max_snowfall_in_hr": round(max(snows), 3),
                "avg_temp_f": round(sum(temps) / len(temps), 1),
            }
        )

    return matched_weather, heatmap_hours
