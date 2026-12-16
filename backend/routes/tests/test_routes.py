"""Automated tests for Module 03 OSRM routing, comparison, and selection."""
from unittest.mock import MagicMock, patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase
from rest_framework import status
from rest_framework.test import APIClient


def _make_osrm_route(
    distance: float,
    duration: float,
    summary: str,
    coords: list[list[float]] | None = None,
) -> dict:
    return {
        "distance": distance,
        "duration": duration,
        "geometry": {
            "type": "LineString",
            "coordinates": coords
            or [[76.9628, 11.0018], [78.1460, 11.6643], [80.2702, 13.0837]],
        },
        "legs": [
            {
                "summary": summary,
                "distance": distance,
                "duration": duration,
                "steps": [
                    {
                        "name": "NH 544",
                        "distance": distance,
                        "duration": duration,
                        "maneuver": {"type": "depart", "modifier": "straight"},
                    }
                ],
            }
        ],
    }


def _valid_journey_payload() -> dict:
    return {
        "journey_id": "journey-test-001",
        "origin": {
            "id": "geoapify:coim",
            "name": "Coimbatore",
            "address": "Coimbatore, TN, India",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "country": "India",
            "latitude": 11.001812,
            "longitude": 76.962842,
        },
        "destination": {
            "id": "geoapify:chen",
            "name": "Chennai",
            "address": "Chennai, TN, India",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "country": "India",
            "latitude": 13.083694,
            "longitude": 80.270186,
        },
        "departure_datetime": "2026-12-20T08:00:00+05:30",
        "departure_timezone": "Asia/Kolkata",
        "load_weight_lb": 35000,
    }


THREE_ROUTE_OSRM_RESPONSE = {
    "code": "Ok",
    "routes": [
        # Route A: 500 km, 8h (fastest & balanced)
        _make_osrm_route(500000.0, 28800.0, "NH 544 & NH 48"),
        # Route B: 485 km, 9h (shortest distance)
        _make_osrm_route(485000.0, 32400.0, "NH 79"),
        # Route C: 540 km, 9.5h
        _make_osrm_route(540000.0, 34200.0, "NH 44 & NH 38"),
    ],
}


class RouteEndpointsTests(SimpleTestCase):
    """Verify OSRM route generation, comparison, ETA, and selection."""

    def setUp(self) -> None:
        self.client = APIClient()
        cache.clear()

    @patch("routes.services.osrm_service.requests.get")
    def test_generate_three_alternatives_conversions_eta_and_comparison(
        self, mock_get: MagicMock
    ) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = THREE_ROUTE_OSRM_RESPONSE
        mock_get.return_value = mock_resp

        response = self.client.post(
            "/api/v1/routes/generate/",
            data=_valid_journey_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["alternatives_count"], 3)
        self.assertIsNone(body["alternatives_notice"])
        self.assertIn("Truck-specific road restrictions", body["truck_notice"])

        routes = body["routes"]
        self.assertEqual(len(routes), 3)

        route_a = routes[0]
        self.assertEqual(route_a["route_name"], "Route A")
        self.assertEqual(route_a["distance_meters"], 500000.0)
        self.assertEqual(route_a["distance_km"], 500.0)
        self.assertEqual(route_a["duration_seconds"], 28800.0)
        self.assertEqual(route_a["duration_minutes"], 480.0)
        self.assertEqual(route_a["duration_formatted"], "8h")
        # 08:00+05:30 + 8h = 16:00+05:30
        self.assertEqual(
            route_a["estimated_arrival_datetime"], "2026-12-20T16:00:00+05:30"
        )
        self.assertIn("Fastest", route_a["badges"])
        self.assertIn("Preliminary Pick", route_a["badges"])

        route_b = routes[1]
        self.assertEqual(route_b["distance_km"], 485.0)
        self.assertIn("Shortest", route_b["badges"])

        comp = body["comparison"]
        self.assertEqual(comp["shortest_route_id"], route_b["route_id"])
        self.assertEqual(comp["fastest_route_id"], route_a["route_id"])
        self.assertEqual(comp["preliminary_recommended_route_id"], route_a["route_id"])

    @patch("routes.services.osrm_service.requests.get")
    def test_generate_fewer_than_three_alternatives_includes_notice(
        self, mock_get: MagicMock
    ) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "code": "Ok",
            "routes": [_make_osrm_route(120500.0, 7200.0, "NH 544")],
        }
        mock_get.return_value = mock_resp

        response = self.client.post(
            "/api/v1/routes/generate/",
            data=_valid_journey_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(body["alternatives_count"], 1)
        self.assertIn("fewer than 3 alternatives", body["alternatives_notice"])

    @patch("routes.services.osrm_service.requests.get")
    def test_no_route_found_returns_404(self, mock_get: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"code": "NoRoute", "routes": []}
        mock_get.return_value = mock_resp

        response = self.client.post(
            "/api/v1/routes/generate/",
            data=_valid_journey_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.json()["error"]["code"], "no_route_found")

    def test_invalid_origin_destination_weight_and_datetime_return_400(self) -> None:
        p1 = _valid_journey_payload()
        p1["origin"]["latitude"] = 99.0
        self.assertEqual(
            self.client.post("/api/v1/routes/generate/", data=p1, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        p2 = _valid_journey_payload()
        p2["destination"]["longitude"] = 190.0
        self.assertEqual(
            self.client.post("/api/v1/routes/generate/", data=p2, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        p3 = _valid_journey_payload()
        p3["load_weight_lb"] = -100
        self.assertEqual(
            self.client.post("/api/v1/routes/generate/", data=p3, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        p4 = _valid_journey_payload()
        p4["departure_datetime"] = "invalid-dt"
        self.assertEqual(
            self.client.post("/api/v1/routes/generate/", data=p4, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    @patch("routes.services.osrm_service.requests.get", side_effect=requests.Timeout("timeout"))
    def test_osrm_timeout_returns_504(self, _mock_get: MagicMock) -> None:
        response = self.client.post(
            "/api/v1/routes/generate/",
            data=_valid_journey_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_504_GATEWAY_TIMEOUT)
        self.assertEqual(response.json()["error"]["code"], "osrm_timeout")

    @patch("routes.services.osrm_service.requests.get")
    def test_osrm_server_error_returns_502(self, mock_get: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_get.return_value = mock_resp

        response = self.client.post(
            "/api/v1/routes/generate/",
            data=_valid_journey_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(response.json()["error"]["code"], "osrm_provider_error")

    @patch("routes.services.osrm_service.requests.get")
    def test_invalid_provider_geometry_returns_502(self, mock_get: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "code": "Ok",
            "routes": [
                {
                    "distance": 1000,
                    "duration": 100,
                    "geometry": {"type": "Point", "coordinates": [76.9, 11.0]},
                }
            ],
        }
        mock_get.return_value = mock_resp

        response = self.client.post(
            "/api/v1/routes/generate/",
            data=_valid_journey_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)

    @patch("routes.services.osrm_service.requests.get")
    def test_route_selection_valid_and_invalid(self, mock_get: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = THREE_ROUTE_OSRM_RESPONSE
        mock_get.return_value = mock_resp

        gen_resp = self.client.post(
            "/api/v1/routes/generate/",
            data=_valid_journey_payload(),
            format="json",
        )
        self.assertEqual(gen_resp.status_code, status.HTTP_200_OK)
        journey_id = gen_resp.json()["journey_id"]
        route_b_id = gen_resp.json()["routes"][1]["route_id"]

        # Valid selection
        sel_resp = self.client.post(
            "/api/v1/routes/select/",
            data={"journey_id": journey_id, "route_id": route_b_id},
            format="json",
        )
        self.assertEqual(sel_resp.status_code, status.HTTP_200_OK)
        sel_body = sel_resp.json()
        self.assertTrue(sel_body["success"])
        self.assertEqual(sel_body["next_step"], "weather_analysis")
        self.assertEqual(sel_body["selected_route"]["route_id"], route_b_id)

        # Invalid route_id for existing journey
        bad_route = self.client.post(
            "/api/v1/routes/select/",
            data={"journey_id": journey_id, "route_id": "non-existent-route"},
            format="json",
        )
        self.assertEqual(bad_route.status_code, status.HTTP_400_BAD_REQUEST)

        # Unknown journey_id
        bad_journey = self.client.post(
            "/api/v1/routes/select/",
            data={"journey_id": "unknown-journey-id", "route_id": route_b_id},
            format="json",
        )
        self.assertEqual(bad_journey.status_code, status.HTTP_404_NOT_FOUND)
