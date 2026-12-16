"""Configurable weather provider abstraction (defaults to Open-Meteo)."""
from typing import Any, Protocol

from django.conf import settings

from weather.services.open_meteo_service import (
    WeatherProviderError,
    fetch_forecasts_for_checkpoints,
    fetch_point_forecast,
)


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


def get_weather_provider() -> WeatherProvider:
    """Resolve the configured weather provider from Django settings."""
    provider_key = getattr(settings, "WEATHER_PROVIDER", "open_meteo").strip().lower()
    if provider_key == "open_meteo":
        return OpenMeteoProvider()
    raise WeatherProviderError(f"Unsupported weather provider: '{provider_key}'.")
