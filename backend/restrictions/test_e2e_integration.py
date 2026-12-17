"""End-to-end integration tests across Modules 02, 03, 04, and 05 with mocked providers."""
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient


def _future_iso(hours: int = 24) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def _mock_osrm_payload(num_routes: int = 3) -> dict:
    routes = []
    specs = [
        # (distance_m, duration_s, mid_lat, mid_lng)
        (150000.0, 7200.0, 12.1000, 78.1000),  # Route A: shortest
        (170000.0, 8100.0, 12.4000, 78.4000),  # Route B: medium
        (190000.0, 9000.0, 12.7000, 78.7000),  # Route C: longest
    ]
    for dist, dur, mid_lat, mid_lng in specs[:num_routes]:
        routes.append(
            {
                "distance": dist,
                "duration": dur,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[77.5946, 12.9716], [mid_lng, mid_lat], [80.2707, 13.0827]],
                },
                "legs": [{"summary": f"Highway {int(dist/1000)}", "steps": []}],
            }
        )
    return {"code": "Ok", "routes": routes}


def _mock_open_meteo_item(wind_kmh: float = 15.0) -> dict:
    base_dt = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    times = [(base_dt + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(96)]
    n = len(times)
    return {
        "timezone": "Asia/Kolkata",
        "hourly": {
            "time": times,
            "temperature_2m": [25.0] * n,
            "precipitation_probability": [10] * n,
            "precipitation": [0.0] * n,
            "rain": [0.0] * n,
            "snowfall": [0.0] * n,
            "weather_code": [0] * n,
            "visibility": [10000.0] * n,
            "wind_speed_10m": [wind_kmh] * n,
            "wind_gusts_10m": [wind_kmh * 1.1] * n,
            "cape": [50.0] * n,
        },
    }


def _http_get_router(*, num_routes: int = 3, wind_by_lat: dict[float, float] | None = None, weather_status: int = 200):
    def _fn(url: str, *args, **kwargs):
        if "router.project-osrm.org" in url or "/route/v1/" in url:
            return MagicMock(status_code=200, json=lambda: _mock_osrm_payload(num_routes))
        if weather_status >= 400:
            return MagicMock(status_code=weather_status)
        return _open_meteo_side_effect(wind_by_lat)(url, *args, **kwargs)

    return _fn
def _open_meteo_side_effect(wind_by_lat: dict[float, float] | None = None):
    def _fn(*_args, **kwargs):
        lats = [float(x) for x in str(kwargs["params"]["latitude"]).split(",")]
        items = []
        for lat in lats:
            wind = 15.0
            if wind_by_lat:
                for k, v in wind_by_lat.items():
                    if abs(lat - k) < 0.25:
                        wind = v
                        break
            items.append(_mock_open_meteo_item(wind_kmh=wind))
        r = MagicMock()
        r.status_code = 200
        r.json.return_value = items[0] if len(items) == 1 else items
        return r

    return _fn


class EndToEndJourneyIntegrationTests(TestCase):
    """Test complete journey from validation -> routes -> weather + restrictions -> recommendation."""

    def setUp(self) -> None:
        self.client = APIClient()
        cache.clear()

    def _run_pipeline(self, truck_profile: dict | None = None) -> tuple[dict, dict]:
        tp = truck_profile or {
            "truck_type": "semi_trailer",
            "height_m": 4.0,
            "width_m": 2.5,
            "length_m": 16.0,
            "tare_weight_kg": 8000,
            "payload_capacity_kg": 22000,
            "actual_payload_kg": 12000,
            "axle_count": 5,
            "is_loaded": True,
        }
        val_resp = self.client.post(
            "/api/v1/journeys/validate/",
            data={
                "origin": {
                    "id": "orig-1",
                    "name": "Bengaluru",
                    "latitude": 12.9716,
                    "longitude": 77.5946,
                },
                "destination": {
                    "id": "dest-1",
                    "name": "Chennai",
                    "latitude": 13.0827,
                    "longitude": 80.2707,
                },
                "departure_datetime": _future_iso(12),
                "departure_timezone": "Asia/Kolkata",
                "truck_profile": tp,
            },
            format="json",
        )
        self.assertEqual(val_resp.status_code, status.HTTP_200_OK)
        journey = val_resp.json()["journey"]

        route_resp = self.client.post(
            "/api/v1/routes/generate/",
            data={
                "journey_id": journey["journey_id"],
                "origin": journey["origin"],
                "destination": journey["destination"],
                "departure_datetime": journey["departure_datetime"],
                "departure_timezone": journey["departure_timezone"],
                "load_weight_lb": journey["load_weight_lb"],
                "truck_profile": journey["truck_profile"],
            },
            format="json",
        )
        self.assertEqual(route_resp.status_code, status.HTTP_200_OK)
        return journey, route_resp.json()

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_01_compatible_truck_and_clear_restrictions(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=3)
        mock_overpass.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                "elements": [
                    {
                        "type": "way",
                        "id": 1,
                        "center": {"lat": 12.1000, "lon": 78.1000},
                        "tags": {"maxheight": "4.8", "maxweight": "35 t"},
                    }
                ]
            },
        )

        journey, route_data = self._run_pipeline()
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 25},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        body = resp.json()
        self.assertEqual(len(body["routes"]), 3)
        self.assertEqual(body["recommendation"]["recommended_route_id"], route_data["routes"][0]["route_id"])
        self.assertEqual(body["routes"][0]["restrictions"]["status"], "COMPATIBLE")

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_02_and_06_shortest_route_bridge_clearance_violation_excluded(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=3)
        mock_overpass.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                "elements": [
                    {
                        "type": "way",
                        "id": 10,
                        "center": {"lat": 12.1000, "lon": 78.1000},  # On Route A (shortest)
                        "tags": {"bridge": "yes", "maxheight": "3.6"},
                    }
                ]
            },
        )

        journey, route_data = self._run_pipeline()
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 25},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        body = resp.json()
        # Route A is shortest, but has bridge violation -> must recommend Route B
        self.assertEqual(body["routes"][0]["restrictions"]["status"], "VIOLATION")
        self.assertFalse(body["routes"][0]["risk_summary"]["eligible"])
        self.assertNotEqual(body["recommendation"]["recommended_route_id"], route_data["routes"][0]["route_id"])
        self.assertEqual(body["recommendation"]["recommended_route_id"], route_data["routes"][1]["route_id"])

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_03_and_04_weight_limit_and_multiple_restrictions(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=2)
        mock_overpass.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                "elements": [
                    {
                        "type": "way",
                        "id": 20,
                        "center": {"lat": 12.1000, "lon": 78.1000},
                        "tags": {"maxweight": "15 t", "maxwidth": "2.2", "narrow": "yes"},
                    }
                ]
            },
        )

        journey, route_data = self._run_pipeline()
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 25},
            format="json",
        )
        body = resp.json()
        self.assertEqual(body["routes"][0]["restrictions"]["violation_count"], 2)
        self.assertEqual(body["routes"][0]["restrictions"]["warning_count"], 1)
        self.assertEqual(body["recommendation"]["recommended_route_id"], route_data["routes"][1]["route_id"])

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_05_weather_risk_differs_between_alternatives(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(
            num_routes=2, wind_by_lat={12.10: 100.0, 12.40: 15.0}
        )
        mock_overpass.return_value = MagicMock(status_code=200, json=lambda: {"elements": []})

        journey, route_data = self._run_pipeline()
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 25},
            format="json",
        )
        body = resp.json()
        self.assertFalse(body["routes"][0]["risk_summary"]["eligible"])
        self.assertEqual(body["recommendation"]["recommended_route_id"], route_data["routes"][1]["route_id"])

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_07_all_routes_ineligible_returns_no_suitable_route(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=2)
        mock_overpass.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                "elements": [
                    {"type": "way", "id": 30, "center": {"lat": 12.1000, "lon": 78.1000}, "tags": {"hgv": "no"}},
                    {"type": "way", "id": 31, "center": {"lat": 12.4000, "lon": 78.4000}, "tags": {"maxheight": "3.5"}},
                ]
            },
        )

        journey, _ = self._run_pipeline()
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 25},
            format="json",
        )
        body = resp.json()
        self.assertIsNone(body["recommendation"]["recommended_route_id"])
        self.assertTrue(body["recommendation"]["no_suitable_route"])
        self.assertIn("No suitable route found", body["recommendation"]["reason"])

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_08_overpass_unavailable_returns_unknown_coverage_gracefully(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=2)
        mock_overpass.return_value = MagicMock(status_code=503)

        journey, _ = self._run_pipeline()
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 25},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["routes"][0]["restrictions"]["status"], "UNKNOWN")
        self.assertEqual(resp.json()["routes"][0]["restrictions"]["data_coverage"], "UNKNOWN")

    @patch("requests.get")
    def test_09_open_meteo_unavailable_returns_unknown_when_no_fallback(
        self, mock_get: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=2, weather_status=503)

        journey, _ = self._run_pipeline()
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 25},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["provider_status"], "UNAVAILABLE")
        self.assertEqual(
            resp.json()["routes"][0]["risk_assessment"]["weather_risk"]["level"],
            "UNKNOWN",
        )

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_10_partial_restriction_data_marked_partial(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=2)
        mock_overpass.return_value = MagicMock(
            status_code=200,
            json=lambda: {
                "elements": [
                    {
                        "type": "way",
                        "id": 40,
                        "center": {"lat": 12.1000, "lon": 78.1000},
                        "tags": {"maxheight": "4.5", "maxweight": "unknown_val"},
                    }
                ]
            },
        )

        journey, _ = self._run_pipeline()
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 25},
            format="json",
        )
        self.assertEqual(resp.json()["routes"][0]["restrictions"]["data_coverage"], "PARTIAL")

    def test_11_invalid_truck_profile_rejected(self) -> None:
        resp = self.client.post(
            "/api/v1/journeys/validate/",
            data={
                "origin": {"id": "1", "name": "A", "latitude": 12.97, "longitude": 77.59},
                "destination": {"id": "2", "name": "B", "latitude": 13.08, "longitude": 80.27},
                "departure_datetime": _future_iso(12),
                "departure_timezone": "Asia/Kolkata",
                "truck_profile": {"height_m": -1, "width_m": 2.5, "length_m": 10, "tare_weight_kg": 5000, "payload_capacity_kg": 10000, "axle_count": 3},
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_12_single_route_no_alternative_handled_cleanly(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=1)
        mock_overpass.return_value = MagicMock(status_code=200, json=lambda: {"elements": []})

        journey, route_data = self._run_pipeline()
        self.assertEqual(route_data["alternatives_count"], 1)
        self.assertIsNotNone(route_data["alternatives_notice"])
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 25},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.json()["routes"]), 1)
