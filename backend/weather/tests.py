"""Automated tests for Open-Meteo integration, checkpoint sampling, and risk engine."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
import tempfile
import time
from unittest.mock import MagicMock, patch

import requests
from django.conf import settings
from django.core.cache import cache
from django.core.cache.backends.filebased import FileBasedCache
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from weather.services.checkpoint_service import sample_route_checkpoints
from weather.services.open_meteo_service import (
    WeatherProviderError,
    _extract_weather_at_index,
    fetch_forecasts_for_checkpoints,
)
from weather.services.risk_engine_service import classify_checkpoint_risk


def _mock_open_meteo_payload(
    wind_kmh: float = 25.0,
    snow_cm: float = 0.0,
    rain_mm: float = 0.0,
    visibility_m: float = 10000.0,
    weather_code: int = 0,
    cape: float = 100.0,
) -> dict:
    times = [f"2026-12-20T{h:02d}:00" for h in range(24)] + [
        f"2026-12-21T{h:02d}:00" for h in range(24)
    ]
    n = len(times)
    return {
        "timezone": "Asia/Kolkata",
        "current": {
            "temperature_2m": 26.0,
            "wind_speed_10m": wind_kmh,
        },
        "daily": {
            "temperature_2m_max": [31.0] * 7,
            "temperature_2m_min": [21.0] * 7,
        },
        "hourly": {
            "time": times,
            "temperature_2m": [24.0] * n,
            "relative_humidity_2m": [65] * n,
            "apparent_temperature": [25.0] * n,
            "precipitation_probability": [20] * n,
            "precipitation": [rain_mm] * n,
            "rain": [rain_mm] * n,
            "snowfall": [snow_cm] * n,
            "weather_code": [weather_code] * n,
            "visibility": [visibility_m] * n,
            "wind_speed_10m": [wind_kmh] * n,
            "wind_gusts_10m": [wind_kmh * 1.2] * n,
            "wind_direction_10m": [180] * n,
            "is_day": [1] * n,
            "cape": [cape] * n,
            "lifted_index": [1.0] * n,
        },
    }


class OpenMeteoWeatherTests(TestCase):
    """Comprehensive tests for Open-Meteo integration across Indian corridors."""

    def setUp(self) -> None:
        self.client = APIClient()
        cache.clear()

    @patch("weather.services.open_meteo_service.requests.get")
    def test_weather_fetch_coimbatore_coordinates(self, mock_get: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = _mock_open_meteo_payload(wind_kmh=18.0)
        mock_get.return_value = mock_resp

        resp = self.client.get(
            "/api/v1/weather/forecast/", {"lat": "11.0168", "lng": "76.9558"}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.json()["success"])
        _, kwargs = mock_get.call_args
        self.assertEqual(kwargs["params"]["models"], "best_match")
        self.assertEqual(kwargs["params"]["timezone"], "Asia/Kolkata")
        self.assertEqual(kwargs["params"]["forecast_days"], 7)

    @patch("weather.services.open_meteo_service.requests.get")
    def test_weather_fetch_mumbai_coordinates(self, mock_get: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = _mock_open_meteo_payload(rain_mm=12.0)
        mock_get.return_value = mock_resp

        resp = self.client.get(
            "/api/v1/weather/forecast/", {"lat": "19.0760", "lng": "72.8777"}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["forecast"]["timezone"], "Asia/Kolkata")

    @patch("weather.services.open_meteo_service.requests.get")
    def test_multiple_checkpoints_batched_in_one_request(
        self, mock_get: MagicMock
    ) -> None:
        checkpoints = [
            {
                "latitude": 12.9716,
                "longitude": 77.5946,
                "eta_datetime": "2026-12-20T08:00:00+05:30",
            },
            {
                "latitude": 15.1394,
                "longitude": 76.9214,
                "eta_datetime": "2026-12-20T12:00:00+05:30",
            },
            {
                "latitude": 17.3850,
                "longitude": 78.4867,
                "eta_datetime": "2026-12-20T16:00:00+05:30",
            },
        ]
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [_mock_open_meteo_payload() for _ in checkpoints]
        mock_get.return_value = mock_resp

        matched, heatmap = fetch_forecasts_for_checkpoints(
            checkpoints, timezone_name="Asia/Kolkata"
        )
        self.assertEqual(len(matched), 3)
        self.assertEqual(len(heatmap), 48)
        mock_get.assert_called_once()
        _, kwargs = mock_get.call_args
        self.assertEqual(kwargs["params"]["latitude"], "12.97,15.14,17.39")

    def test_invalid_coordinates_return_400(self) -> None:
        for params in (
            {"lat": "95.0", "lng": "77.0"},
            {"lat": "12.0", "lng": "185.0"},
            {"lat": "abc", "lng": "77.0"},
        ):
            resp = self.client.get("/api/v1/weather/forecast/", params)
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(resp.json()["error"]["code"], "invalid_coordinates")

    @patch("weather.services.open_meteo_service.time.sleep")
    @patch(
        "weather.services.open_meteo_service.requests.get",
        side_effect=requests.Timeout("timeout"),
    )
    def test_open_meteo_timeout_retries_and_returns_504(
        self, mock_get: MagicMock, _mock_sleep: MagicMock
    ) -> None:
        resp = self.client.get(
            "/api/v1/weather/forecast/", {"lat": "22.5726", "lng": "88.3639"}
        )
        self.assertEqual(resp.status_code, status.HTTP_504_GATEWAY_TIMEOUT)
        self.assertEqual(resp.json()["error"]["code"], "weather_timeout")
        self.assertEqual(mock_get.call_count, 2)

    @patch("weather.services.open_meteo_service.time.sleep")
    @patch("weather.services.open_meteo_service.requests.get")
    def test_open_meteo_unavailable_returns_502(
        self, mock_get: MagicMock, _mock_sleep: MagicMock
    ) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 503
        mock_get.return_value = mock_resp

        resp = self.client.get(
            "/api/v1/weather/forecast/", {"lat": "26.1445", "lng": "91.7362"}
        )
        self.assertEqual(resp.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(resp.json()["error"]["code"], "weather_provider_error")

    def test_missing_weather_values_raise_without_fabricating(self) -> None:
        hourly = {
            "wind_speed_10m": [None],
            "rain": [0.0],
            "snowfall": [0.0],
            "temperature_2m": [20.0],
        }
        with self.assertRaises(WeatherProviderError):
            _extract_weather_at_index(hourly, 0)

    def test_weather_risk_classification_and_advisory_factors(self) -> None:
        base = {"rain_in_hr": 0.0, "snowfall_in_hr": 0.0}
        self.assertEqual(
            classify_checkpoint_risk({**base, "wind_speed_mph": 55.0}, 10000.0)["risk_level"],
            "No Travel",
        )
        self.assertEqual(
            classify_checkpoint_risk({**base, "wind_speed_mph": 48.0}, 35000.0)["risk_level"],
            "No Travel",
        )
        self.assertEqual(
            classify_checkpoint_risk({**base, "wind_speed_mph": 40.0}, 45000.0)["risk_level"],
            "Severe",
        )

        # Extended advisory factors (visibility, thunderstorm, precip probability)
        advisory = classify_checkpoint_risk(
            {
                "wind_speed_mph": 20.0,
                "rain_in_hr": 0.0,
                "snowfall_in_hr": 0.0,
                "visibility_m": 400.0,
                "weather_code": 95,
                "precipitation_probability": 85,
            },
            30000.0,
        )
        self.assertGreaterEqual(len(advisory["advisory_factors"]), 3)
        self.assertIn("disclaimer", advisory)

    @patch("weather.services.open_meteo_service.requests.get")
    def test_indian_timezone_conversion_and_dynamic_corridor(
        self, mock_get: MagicMock
    ) -> None:
        # Bengaluru -> Hyderabad dynamic corridor
        def side_effect(*_args, **kwargs):
            lats = kwargs["params"]["latitude"].split(",")
            resp = MagicMock()
            resp.status_code = 200
            resp.json.return_value = [
                _mock_open_meteo_payload(wind_kmh=20.0) for _ in lats
            ]
            return resp

        mock_get.side_effect = side_effect

        payload = {
            "journey_id": "blr-hyd-001",
            "interval_miles": 50,
            "journey": {
                "departure_datetime": "2026-12-20T08:00:00+05:30",
                "departure_timezone": "Asia/Kolkata",
                "load_weight_lb": 35000,
            },
            "routes": [
                {
                    "route_id": "blr-hyd-route-a",
                    "route_name": "Route A",
                    "distance_km": 570.0,
                    "distance_meters": 570000.0,
                    "duration_seconds": 32400.0,
                    "duration_formatted": "9h",
                    "estimated_arrival_datetime": "2026-12-20T17:00:00+05:30",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[77.5946, 12.9716], [78.4867, 17.3850]],
                    },
                }
            ],
        }
        resp = self.client.post("/api/v1/weather/analyze/", data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        cps = resp.json()["routes"][0]["checkpoints"]
        self.assertTrue(cps[0]["eta_datetime"].endswith("+05:30"))
        self.assertTrue(cps[-1]["eta_datetime"].endswith("+05:30"))

    def test_checkpoint_sampling_10_25_50_intervals(self) -> None:
        coords = [[76.9628, 11.0018], [78.5, 12.0], [80.2702, 13.0837]]
        dep = datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc)
        for interval in (10, 25, 50):
            cps = sample_route_checkpoints(
                coordinates=coords,
                total_distance_meters=160934.4,
                total_duration_seconds=7200.0,
                departure_dt=dep,
                departure_timezone="Asia/Kolkata",
                interval_miles=interval,
            )
            self.assertEqual(cps[0]["mile_marker"], 0.0)
            self.assertEqual(cps[-1]["mile_marker"], 100.0)

    @patch("weather.services.open_meteo_service.requests.get")
    def test_checkpoint_caching_and_429_fail_fast(
        self, mock_get: MagicMock
    ) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [_mock_open_meteo_payload()]
        mock_get.return_value = mock_resp

        checkpoints = [
            {
                "latitude": 11.0168,
                "longitude": 76.9558,
                "eta_datetime": "2026-12-20T08:00:00+05:30",
            }
        ]
        fetch_forecasts_for_checkpoints(checkpoints, timezone_name="Asia/Kolkata")
        fetch_forecasts_for_checkpoints(checkpoints, timezone_name="Asia/Kolkata")
        self.assertEqual(mock_get.call_count, 1)

        cache.clear()
        mock_get.reset_mock()
        rate_resp = MagicMock()
        rate_resp.status_code = 429
        mock_get.return_value = rate_resp

        resp = self.client.get(
            "/api/v1/weather/forecast/", {"lat": "11.0168", "lng": "76.9558"}
        )
        self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(mock_get.call_count, 1)

    @patch("weather.services.open_meteo_service.requests.get")
    def test_open_meteo_request_instrumentation_logs_miss_and_hit(
        self, mock_get: MagicMock
    ) -> None:
        def _dynamic_resp(*_args, **kwargs):
            lat_count = len(str(kwargs["params"]["latitude"]).split(","))
            r = MagicMock()
            r.status_code = 200
            r.json.return_value = (
                _mock_open_meteo_payload()
                if lat_count == 1
                else [_mock_open_meteo_payload() for _ in range(lat_count)]
            )
            return r

        mock_get.side_effect = _dynamic_resp

        checkpoints = [
            {
                "latitude": 12.9716,
                "longitude": 77.5946,
                "eta_datetime": "2026-12-20T08:00:00+05:30",
            },
            {
                "latitude": 17.3850,
                "longitude": 78.4867,
                "eta_datetime": "2026-12-20T16:00:00+05:30",
            },
        ]

        with self.assertLogs("weather.open_meteo", level="INFO") as logs:
            fetch_forecasts_for_checkpoints(checkpoints, timezone_name="Asia/Kolkata")
            fetch_forecasts_for_checkpoints(checkpoints, timezone_name="Asia/Kolkata")

        joined = "\n".join(logs.output)
        self.assertIn("cache=MISS", joined)
        self.assertIn("coordinates=2", joined)
        self.assertIn("variables=10", joined)
        self.assertIn("attempts=1", joined)
        self.assertIn("http_status=200", joined)
        self.assertIn("estimated_api_calls=2", joined)
        self.assertIn("cache=HIT", joined)
        self.assertIn("http_status=CACHED", joined)
        self.assertIn("estimated_api_calls=0", joined)

    @patch("weather.services.open_meteo_service.requests.get")
    def test_route_weather_cache_hit_and_interval_isolation(
        self, mock_get: MagicMock
    ) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.side_effect = lambda: [
            _mock_open_meteo_payload() for _ in range(100)
        ]
        # Return exact count matching requested coordinates
        def _dynamic_resp(*_args, **kwargs):
            lat_count = len(str(kwargs["params"]["latitude"]).split(","))
            r = MagicMock()
            r.status_code = 200
            r.json.return_value = (
                _mock_open_meteo_payload()
                if lat_count == 1
                else [_mock_open_meteo_payload() for _ in range(lat_count)]
            )
            return r

        mock_get.side_effect = _dynamic_resp

        routes = [
            {
                "route_id": f"route-{idx}",
                "route_name": f"Route {idx}",
                "distance_km": 160.0,
                "distance_meters": 160934.4,
                "duration_seconds": 7200.0,
                "duration_formatted": "2h",
                "estimated_arrival_datetime": "2026-12-20T10:00:00+05:30",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [77.5946, 12.9716],
                        [77.8 + idx * 0.15, 13.5 + idx * 0.1],
                        [78.4867, 17.3850],
                    ],
                },
            }
            for idx in range(3)
        ]

        base_payload = {
            "journey_id": "cache-test-001",
            "interval_miles": 25,
            "journey": {
                "departure_datetime": "2026-12-20T08:00:00+05:30",
                "departure_timezone": "Asia/Kolkata",
                "load_weight_lb": 35000,
            },
            "routes": routes,
        }

        resp1 = self.client.post("/api/v1/weather/analyze/", data=base_payload, format="json")
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp1.json()["routes"]), 3)
        self.assertEqual(mock_get.call_count, 1)

        # Second call with same journey_id & interval_miles hits route-level cache
        resp2 = self.client.post("/api/v1/weather/analyze/", data=base_payload, format="json")
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp2.json()["routes"]), 3)
        self.assertEqual(mock_get.call_count, 1)

        # Different interval_miles must not return the 25-mi cached payload
        payload_10mi = {**base_payload, "interval_miles": 10}
        resp3 = self.client.post("/api/v1/weather/analyze/", data=payload_10mi, format="json")
        self.assertEqual(resp3.status_code, status.HTTP_200_OK)
        self.assertEqual(resp3.json()["interval_miles"], 10)
        self.assertEqual(mock_get.call_count, 2)

        # Different load_weight_lb must not reuse the 35,000 lb cached analysis
        payload_heavy = {
            **base_payload,
            "journey": {**base_payload["journey"], "load_weight_lb": 45000},
        }
        resp_heavy = self.client.post("/api/v1/weather/analyze/", data=payload_heavy, format="json")
        self.assertEqual(resp_heavy.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_heavy.json()["load_weight_lb"], 45000.0)
        self.assertNotEqual(resp_heavy.json()["load_weight_lb"], resp1.json()["load_weight_lb"])
        # Re-querying original 35,000 lb still returns 35,000 lb from its own cache key
        resp1_again = self.client.post("/api/v1/weather/analyze/", data=base_payload, format="json")
        self.assertEqual(resp1_again.status_code, status.HTTP_200_OK)
        self.assertEqual(resp1_again.json()["load_weight_lb"], 35000.0)

        # Corrupted cache entry is ignored and safely re-fetched when checkpoints are uncached
        cache.clear()
        cache.set("routewise:weather:v2:cache-test-001:50:35000.0", {"success": False}, timeout=60)
        payload_50mi = {**base_payload, "interval_miles": 50}
        resp4 = self.client.post("/api/v1/weather/analyze/", data=payload_50mi, format="json")
        self.assertEqual(resp4.status_code, status.HTTP_200_OK)
        self.assertEqual(mock_get.call_count, 3)

    @override_settings(OPEN_METEO_CACHE_TTL_SECONDS=1)
    @patch("weather.services.open_meteo_service.requests.get")
    def test_route_weather_cache_expiry(self, mock_get: MagicMock) -> None:
        def _dynamic_resp(*_args, **kwargs):
            lat_count = len(str(kwargs["params"]["latitude"]).split(","))
            r = MagicMock()
            r.status_code = 200
            r.json.return_value = (
                _mock_open_meteo_payload()
                if lat_count == 1
                else [_mock_open_meteo_payload() for _ in range(lat_count)]
            )
            return r

        mock_get.side_effect = _dynamic_resp

        payload = {
            "journey_id": "expiry-test-001",
            "interval_miles": 50,
            "journey": {
                "departure_datetime": "2026-12-20T08:00:00+05:30",
                "departure_timezone": "Asia/Kolkata",
                "load_weight_lb": 30000,
            },
            "routes": [
                {
                    "route_id": "expiry-route-1",
                    "route_name": "Route 1",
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

        resp1 = self.client.post("/api/v1/weather/analyze/", data=payload, format="json")
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.assertEqual(mock_get.call_count, 1)

        time.sleep(1.15)
        resp2 = self.client.post("/api/v1/weather/analyze/", data=payload, format="json")
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertEqual(mock_get.call_count, 2)

    def test_file_based_cache_persists_across_restart(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            writer_cache = FileBasedCache(tmpdir, {})
            writer_cache.set(
                "routewise:weather:restart-001:25",
                {"success": True, "journey_id": "restart-001", "interval_miles": 25},
                timeout=900,
            )
            # New FileBasedCache instance pointing to the same directory simulates server restart
            restarted_cache = FileBasedCache(tmpdir, {})
            persisted = restarted_cache.get("routewise:weather:restart-001:25")
            self.assertIsInstance(persisted, dict)
            self.assertEqual(persisted["journey_id"], "restart-001")

    @patch("weather.services.open_meteo_service.requests.get")
    def test_concurrent_requests_single_flight_protection(
        self, mock_get: MagicMock
    ) -> None:
        def _slow_response(*_args, **_kwargs):
            time.sleep(0.05)
            r = MagicMock()
            r.status_code = 200
            r.json.return_value = [_mock_open_meteo_payload()]
            return r

        mock_get.side_effect = _slow_response

        checkpoints = [
            {
                "latitude": 12.9716,
                "longitude": 77.5946,
                "eta_datetime": "2026-12-20T08:00:00+05:30",
            }
        ]

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [
                pool.submit(
                    fetch_forecasts_for_checkpoints,
                    checkpoints,
                    timezone_name="Asia/Kolkata",
                )
                for _ in range(4)
            ]
            results = [f.result() for f in futures]

        self.assertEqual(len(results), 4)
        self.assertEqual(mock_get.call_count, 1)

    @patch("weather.services.open_meteo_service.requests.get")
    def test_logging_config_and_route_cache_hit_telemetry(
        self, mock_get: MagicMock
    ) -> None:
        loggers_cfg = settings.LOGGING.get("loggers", {})
        for logger_name in (
            "weather.open_meteo",
            "weather.services.open_meteo_service",
            "weather.views",
        ):
            self.assertIn(logger_name, loggers_cfg)
            self.assertEqual(loggers_cfg[logger_name]["level"], "INFO")
            self.assertIn("console", loggers_cfg[logger_name]["handlers"])
            py_logger = logging.getLogger(logger_name)
            self.assertEqual(py_logger.getEffectiveLevel(), logging.INFO)

        def _dynamic_resp(*_args, **kwargs):
            lat_count = len(str(kwargs["params"]["latitude"]).split(","))
            r = MagicMock()
            r.status_code = 200
            r.json.return_value = (
                _mock_open_meteo_payload()
                if lat_count == 1
                else [_mock_open_meteo_payload() for _ in range(lat_count)]
            )
            return r

        mock_get.side_effect = _dynamic_resp

        payload = {
            "journey_id": "log-test-001",
            "interval_miles": 50,
            "journey": {
                "departure_datetime": "2026-12-20T08:00:00+05:30",
                "departure_timezone": "Asia/Kolkata",
                "load_weight_lb": 35000,
            },
            "routes": [
                {
                    "route_id": "log-route-1",
                    "route_name": "Route 1",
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

        resp1 = self.client.post("/api/v1/weather/analyze/", data=payload, format="json")
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)

        with self.assertLogs("weather.views", level="INFO") as view_logs:
            resp2 = self.client.post("/api/v1/weather/analyze/", data=payload, format="json")

        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertEqual(mock_get.call_count, 1)
        joined = "\n".join(view_logs.output)
        self.assertIn("route_weather_cache_hit", joined)
        self.assertIn("cache=HIT", joined)
        self.assertIn("coordinates=0", joined)
        self.assertIn("attempts=0", joined)
        self.assertIn("http_status=200", joined)
        self.assertIn("estimated_api_calls=0", joined)
