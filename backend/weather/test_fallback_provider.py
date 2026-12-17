"""Automated tests for Open-Meteo primary + WeatherAPI.com fallback architecture."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import time
from unittest.mock import MagicMock, patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from weather.services.open_meteo_service import WeatherProviderError
from weather.services.provider import get_weather_metrics, get_weather_provider
from weather.services.weatherapi_service import (
    WEATHERAPI_ATTRIBUTION,
    WeatherAPIAuthError,
    fetch_weatherapi_forecasts_for_checkpoints,
    normalize_weatherapi_hour,
)
from weather.tests import _mock_open_meteo_payload


def _mock_weatherapi_payload(eta_dt: datetime | None = None) -> dict:
    base = (eta_dt or datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc)).replace(
        minute=0, second=0, microsecond=0
    )
    hours = []
    for offset in range(-2, 10):
        t = base + timedelta(hours=offset)
        hours.append(
            {
                "time_epoch": int(t.timestamp()),
                "time": t.strftime("%Y-%m-%d %H:%M"),
                "temp_c": 26.0,
                "temp_f": 78.8,
                "wind_mph": 12.4,
                "wind_kph": 20.0,
                "gust_mph": 18.6,
                "gust_kph": 30.0,
                "precip_mm": 5.0,
                "precip_in": 0.197,
                "snow_cm": 0.0,
                "chance_of_rain": 45,
                "vis_km": 8.5,
                "condition": {"code": 1063, "text": "Patchy rain possible"},
            }
        )
    return {
        "location": {"lat": 12.97, "lon": 77.59},
        "forecast": {"forecastday": [{"hour": hours}]},
    }


def _checkpoints(eta_iso: str = "2026-12-20T08:00:00+00:00") -> list[dict]:
    return [{"latitude": 12.9716, "longitude": 77.5946, "eta_datetime": eta_iso}]


@override_settings(
    WEATHERAPI_API_KEY="test-weatherapi-key",
    WEATHER_PRIMARY_PROVIDER="open_meteo",
    WEATHER_FALLBACK_PROVIDER="weatherapi",
)
class WeatherFallbackUnitTests(SimpleTestCase):
    """Verify unit conversion, timestamp matching, auth errors, and fallback rules."""

    def setUp(self) -> None:
        cache.clear()

    def test_weatherapi_unit_normalization(self) -> None:
        norm = normalize_weatherapi_hour(
            {
                "time": "2026-12-20 08:00",
                "temp_c": 25.0,
                "wind_kph": 32.1869,
                "gust_kph": 48.2803,
                "precip_mm": 12.7,
                "snow_cm": 2.54,
                "chance_of_rain": 80,
                "vis_km": 4.2,
                "condition": {"code": 1189},
            }
        )
        self.assertEqual(norm["temperature_c"], 25.0)
        self.assertEqual(norm["temperature_f"], 77.0)
        self.assertEqual(norm["wind_speed_mph"], 20.0)
        self.assertEqual(norm["wind_gusts_mph"], 30.0)
        self.assertEqual(norm["rain_in_hr"], 0.5)
        self.assertEqual(norm["snowfall_in_hr"], 1.0)
        self.assertEqual(norm["visibility_m"], 4200.0)
        self.assertEqual(norm["precipitation_probability"], 80)
        self.assertEqual(norm["provider_used"], "weatherapi")
        self.assertTrue(norm["fallback_used"])
        self.assertEqual(norm["source_attribution"], WEATHERAPI_ATTRIBUTION)

    def test_weatherapi_timestamp_matching_rejects_out_of_window(self) -> None:
        with patch("weather.services.weatherapi_service.requests.get") as mock_get:
            mock_get.return_value = MagicMock(
                status_code=200,
                json=lambda: _mock_weatherapi_payload(datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc)),
            )
            with self.assertRaises(WeatherProviderError):
                fetch_weatherapi_forecasts_for_checkpoints(
                    _checkpoints("2026-12-25T08:00:00+00:00")
                )

    @patch("weather.services.weatherapi_service.requests.get")
    def test_weatherapi_invalid_api_key_raises_auth_error(self, mock_get: MagicMock) -> None:
        mock_get.return_value = MagicMock(status_code=401)
        with self.assertRaises(WeatherAPIAuthError):
            fetch_weatherapi_forecasts_for_checkpoints(_checkpoints())

    @patch("requests.get")
    def test_open_meteo_succeeds_weatherapi_not_called(
        self, mock_get: MagicMock
    ) -> None:
        wa_calls = 0

        def _router(url: str, *_args, **_kwargs):
            nonlocal wa_calls
            if "weatherapi" in url:
                wa_calls += 1
                return MagicMock(status_code=200, json=lambda: _mock_weatherapi_payload())
            return MagicMock(status_code=200, json=lambda: [_mock_open_meteo_payload()])

        mock_get.side_effect = _router
        provider = get_weather_provider()
        w_list, _, meta = provider.get_checkpoint_forecasts_with_meta(
            _checkpoints("2026-12-20T08:00:00+05:30"), timezone_name="Asia/Kolkata"
        )
        self.assertEqual(len(w_list), 1)
        self.assertEqual(meta["provider_used"], "open_meteo")
        self.assertFalse(meta["fallback_used"])
        self.assertIn("Open-Meteo.com", meta["source_attribution"])
        self.assertEqual(wa_calls, 0)

    @patch("weather.services.open_meteo_service.time.sleep")
    @patch("requests.get")
    def test_open_meteo_timeout_429_500_trigger_weatherapi_fallback(
        self, mock_get: MagicMock, _mock_sleep: MagicMock
    ) -> None:
        provider = get_weather_provider()

        for failure in (
            requests.Timeout("timeout"),
            MagicMock(status_code=429),
            MagicMock(status_code=500),
        ):
            cache.clear()

            def _router(url: str, *_args, fail=failure, **_kwargs):
                if "weatherapi" in url:
                    return MagicMock(status_code=200, json=lambda: _mock_weatherapi_payload())
                if isinstance(fail, Exception):
                    raise fail
                return fail

            mock_get.side_effect = _router

            w_list, _, meta = provider.get_checkpoint_forecasts_with_meta(_checkpoints())
            self.assertEqual(len(w_list), 1)
            self.assertEqual(meta["provider_used"], "weatherapi")
            self.assertTrue(meta["fallback_used"])
            self.assertEqual(meta["source_attribution"], WEATHERAPI_ATTRIBUTION)

        metrics = get_weather_metrics()
        self.assertGreaterEqual(metrics["primary_failures"], 3)
        self.assertGreaterEqual(metrics["fallback_successes"], 3)
        self.assertGreaterEqual(metrics["quota_errors"], 1)

    @patch("weather.services.weatherapi_service.requests.get")
    def test_weatherapi_cache_expiry_and_concurrent_single_flight(
        self, mock_wa: MagicMock
    ) -> None:
        def _slow_wa(*_args, **_kwargs):
            time.sleep(0.04)
            return MagicMock(status_code=200, json=lambda: _mock_weatherapi_payload())

        mock_wa.side_effect = _slow_wa
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [
                pool.submit(fetch_weatherapi_forecasts_for_checkpoints, _checkpoints())
                for _ in range(4)
            ]
            for f in futures:
                f.result()
        # Single-flight + cache ensures only 1 HTTP call for 4 concurrent threads
        self.assertEqual(mock_wa.call_count, 1)

        # Second sequential call hits cache
        fetch_weatherapi_forecasts_for_checkpoints(_checkpoints())
        self.assertEqual(mock_wa.call_count, 1)

        # Cache expiry triggers fresh fetch
        with override_settings(WEATHERAPI_CACHE_TTL_SECONDS=1):
            cache.clear()
            fetch_weatherapi_forecasts_for_checkpoints(_checkpoints())
            self.assertEqual(mock_wa.call_count, 2)
            time.sleep(1.15)
            fetch_weatherapi_forecasts_for_checkpoints(_checkpoints())
            self.assertEqual(mock_wa.call_count, 3)


@override_settings(
    WEATHERAPI_API_KEY="test-weatherapi-key",
    WEATHER_PRIMARY_PROVIDER="open_meteo",
    WEATHER_FALLBACK_PROVIDER="weatherapi",
)
class WeatherFallbackEndpointTests(TestCase):
    """Verify end-to-end API fallback, attribution, and UNKNOWN status when both fail."""

    def setUp(self) -> None:
        self.client = APIClient()
        cache.clear()

    @patch("requests.get")
    def test_both_providers_fail_returns_structured_unknown_without_caching(
        self, mock_get: MagicMock
    ) -> None:
        def _router(url: str, *_args, **_kwargs):
            if "weatherapi" in url:
                return MagicMock(status_code=503)
            return MagicMock(status_code=429)

        mock_get.side_effect = _router

        payload = {
            "journey_id": "both-fail-001",
            "interval_miles": 50,
            "journey": {
                "departure_datetime": "2026-12-20T08:00:00+05:30",
                "departure_timezone": "Asia/Kolkata",
                "load_weight_lb": 35000,
            },
            "routes": [
                {
                    "route_id": "bf-route-1",
                    "route_name": "Route A",
                    "distance_km": 100.0,
                    "distance_meters": 100000.0,
                    "duration_seconds": 3600.0,
                    "duration_formatted": "1h",
                    "estimated_arrival_datetime": "2026-12-20T09:00:00+05:30",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[77.5946, 12.9716], [78.4867, 17.3850]],
                    },
                }
            ],
        }
        resp = self.client.post("/api/v1/weather/analyze/", data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        body = resp.json()
        self.assertEqual(body["weather_provider"], "none")
        self.assertEqual(body["provider_status"], "UNAVAILABLE")
        self.assertEqual(body["routes"][0]["risk_assessment"]["overall_risk_level"], "UNKNOWN")
        self.assertEqual(body["routes"][0]["risk_assessment"]["weather_risk"]["level"], "UNKNOWN")

        # Failed provider response must not be cached as successful weather data
        self.assertIsNone(cache.get("routewise:weather:v2:both-fail-001:50:35000.0"))
