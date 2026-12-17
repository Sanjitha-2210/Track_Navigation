"""Configurable weather provider abstraction with Open-Meteo primary + WeatherAPI fallback."""
import logging
import threading
from typing import Any, Protocol

from django.conf import settings

from weather.services.open_meteo_service import (
    WeatherProviderError,
    WeatherRateLimitError,
    WeatherServiceError,
    fetch_forecasts_for_checkpoints,
    fetch_point_forecast,
)
from weather.services.weatherapi_service import (
    WEATHERAPI_ATTRIBUTION,
    fetch_weatherapi_forecasts_for_checkpoints,
)

logger = logging.getLogger("weather.provider")

_METRICS_LOCK = threading.Lock()
_METRICS: dict[str, int] = {
    "primary_failures": 0,
    "fallback_attempts": 0,
    "fallback_successes": 0,
    "quota_errors": 0,
    "total_requests": 0,
}


def get_weather_metrics() -> dict[str, int]:
    """Return a snapshot of weather provider & fallback counters."""
    with _METRICS_LOCK:
        return dict(_METRICS)


def _inc_metric(key: str) -> None:
    with _METRICS_LOCK:
        _METRICS[key] = _METRICS.get(key, 0) + 1


class WeatherProvider(Protocol):
    """Interface that any weather provider adapter must implement."""

    name: str
    attribution: str

    def get_checkpoint_forecasts(
        self,
        checkpoints: list[dict[str, Any]],
        timezone_name: str | None = None,
        forecast_days: int | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        ...

    def get_point_forecast(
        self,
        latitude: float,
        longitude: float,
        timezone_name: str | None = None,
        forecast_days: int | None = None,
    ) -> dict[str, Any]:
        ...


class OpenMeteoProvider:
    """Open-Meteo non-commercial weather provider (CC BY 4.0)."""

    name = "open_meteo"
    attribution = "Weather data by Open-Meteo.com (CC BY 4.0)"

    def get_checkpoint_forecasts(
        self,
        checkpoints: list[dict[str, Any]],
        timezone_name: str | None = None,
        forecast_days: int | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        return fetch_forecasts_for_checkpoints(
            checkpoints=checkpoints,
            timezone_name=timezone_name,
            forecast_days=forecast_days,
        )

    def get_point_forecast(
        self,
        latitude: float,
        longitude: float,
        timezone_name: str | None = None,
        forecast_days: int | None = None,
    ) -> dict[str, Any]:
        return fetch_point_forecast(
            latitude=latitude,
            longitude=longitude,
            timezone_name=timezone_name,
            forecast_days=forecast_days,
        )


class WeatherAPIProvider:
    """WeatherAPI.com fallback weather provider."""

    name = "weatherapi"
    attribution = WEATHERAPI_ATTRIBUTION

    def get_checkpoint_forecasts(
        self,
        checkpoints: list[dict[str, Any]],
        timezone_name: str | None = None,
        forecast_days: int | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        return fetch_weatherapi_forecasts_for_checkpoints(
            checkpoints=checkpoints,
            timezone_name=timezone_name,
            forecast_days=forecast_days,
        )

    def get_point_forecast(
        self,
        latitude: float,
        longitude: float,
        timezone_name: str | None = None,
        forecast_days: int | None = None,
    ) -> dict[str, Any]:
        raise WeatherProviderError("Point forecast is handled by primary Open-Meteo provider.")


def _build_provider(key: str) -> WeatherProvider:
    cleaned = key.strip().lower()
    if cleaned == "open_meteo":
        return OpenMeteoProvider()
    if cleaned == "weatherapi":
        return WeatherAPIProvider()
    raise WeatherProviderError(f"Unsupported weather provider: '{key}'.")


class FallbackWeatherProvider:
    """Orchestrates primary provider with automatic fallback and structured UNKNOWN on total outage."""

    def __init__(self, primary_key: str, fallback_key: str | None = None) -> None:
        self.primary = _build_provider(primary_key)
        self.fallback = _build_provider(fallback_key) if fallback_key else None
        self.name = self.primary.name
        self.attribution = self.primary.attribution

    def get_checkpoint_forecasts_with_meta(
        self,
        checkpoints: list[dict[str, Any]],
        timezone_name: str | None = None,
        forecast_days: int | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
        _inc_metric("total_requests")
        try:
            weather_list, heatmap = self.primary.get_checkpoint_forecasts(
                checkpoints=checkpoints,
                timezone_name=timezone_name,
                forecast_days=forecast_days,
            )
            return (
                weather_list,
                heatmap,
                {
                    "provider_used": self.primary.name,
                    "fallback_used": False,
                    "source_attribution": self.primary.attribution,
                    "provider_status": "OK",
                    "weather_available": True,
                },
            )
        except WeatherServiceError as primary_exc:
            _inc_metric("primary_failures")
            if isinstance(primary_exc, WeatherRateLimitError):
                _inc_metric("quota_errors")
            logger.warning(
                "weather_primary_failed provider=%s code=%s; attempting fallback=%s",
                self.primary.name,
                primary_exc.code,
                self.fallback.name if self.fallback else "none",
            )

            if self.fallback is None:
                return (
                    [],
                    [],
                    {
                        "provider_used": "none",
                        "fallback_used": False,
                        "source_attribution": "Weather data unavailable",
                        "provider_status": "UNAVAILABLE",
                        "weather_available": False,
                        "error_message": primary_exc.message,
                    },
                )

            _inc_metric("fallback_attempts")
            try:
                weather_list, heatmap = self.fallback.get_checkpoint_forecasts(
                    checkpoints=checkpoints,
                    timezone_name=timezone_name,
                    forecast_days=forecast_days,
                )
                _inc_metric("fallback_successes")
                logger.info(
                    "weather_fallback_succeeded provider=%s",
                    self.fallback.name,
                )
                return (
                    weather_list,
                    heatmap,
                    {
                        "provider_used": self.fallback.name,
                        "fallback_used": True,
                        "source_attribution": self.fallback.attribution,
                        "provider_status": "FALLBACK_OK",
                        "weather_available": True,
                    },
                )
            except WeatherServiceError as fallback_exc:
                if isinstance(fallback_exc, WeatherRateLimitError):
                    _inc_metric("quota_errors")
                logger.warning(
                    "weather_fallback_failed provider=%s code=%s; returning UNKNOWN weather status",
                    self.fallback.name,
                    fallback_exc.code,
                )
                return (
                    [],
                    [],
                    {
                        "provider_used": "none",
                        "fallback_used": True,
                        "source_attribution": "Weather data unavailable",
                        "provider_status": "UNAVAILABLE",
                        "weather_available": False,
                        "error_message": f"{primary_exc.message} Fallback error: {fallback_exc.message}",
                    },
                )

    def get_checkpoint_forecasts(
        self,
        checkpoints: list[dict[str, Any]],
        timezone_name: str | None = None,
        forecast_days: int | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        weather_list, heatmap, meta = self.get_checkpoint_forecasts_with_meta(
            checkpoints=checkpoints,
            timezone_name=timezone_name,
            forecast_days=forecast_days,
        )
        if not meta["weather_available"]:
            raise WeatherProviderError(meta.get("error_message") or "Weather unavailable.")
        return weather_list, heatmap

    def get_point_forecast(
        self,
        latitude: float,
        longitude: float,
        timezone_name: str | None = None,
        forecast_days: int | None = None,
    ) -> dict[str, Any]:
        return self.primary.get_point_forecast(
            latitude=latitude,
            longitude=longitude,
            timezone_name=timezone_name,
            forecast_days=forecast_days,
        )


def get_weather_provider() -> FallbackWeatherProvider:
    """Resolve configured primary + fallback weather providers from Django settings."""
    primary_key = getattr(
        settings,
        "WEATHER_PRIMARY_PROVIDER",
        getattr(settings, "WEATHER_PROVIDER", "open_meteo"),
    )
    fallback_key = getattr(settings, "WEATHER_FALLBACK_PROVIDER", "weatherapi")
    return FallbackWeatherProvider(primary_key=primary_key, fallback_key=fallback_key or None)
