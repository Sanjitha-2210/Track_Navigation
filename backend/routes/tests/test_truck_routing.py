"""Comprehensive tests for resilient HTTP client, Valhalla truck routing, and acceptance scenarios."""
from unittest.mock import MagicMock, patch
import uuid

from django.core.cache import cache
from django.test import TestCase, override_settings
import requests
from rest_framework.test import APIClient

from api.http_client import HttpClientError, RetryConfig, parse_retry_after, resilient_request
from routes.models import Route
from routes.services.valhalla_service import (
    build_valhalla_truck_options,
    decode_polyline6,
)


def _encode_polyline6(coords: list[tuple[float, float]]) -> str:
    """Helper to encode (lat, lng) pairs into Valhalla precision-6 polyline."""
    out: list[str] = []
    prev_lat = 0
    prev_lng = 0
    for lat, lng in coords:
        ilat = int(round(lat * 1e6))
        ilng = int(round(lng * 1e6))
        for val in (ilat - prev_lat, ilng - prev_lng):
            v = ~(val << 1) if val < 0 else (val << 1)
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1F)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        prev_lat = ilat
        prev_lng = ilng
    return "".join(out)


def _sample_valhalla_response(shape1: str, shape2: str) -> dict:
    return {
        "trip": {
            "summary": {"length": 505.2, "time": 28800},
            "legs": [
                {
                    "shape": shape1,
                    "summary": {"length": 505.2, "time": 28800},
                    "maneuvers": [
                        {"street_names": ["NH 544"], "length": 250.0, "time": 14400, "type": 1},
                        {"street_names": ["NH 48"], "length": 255.2, "time": 14400, "type": 1},
                    ],
                }
            ],
        },
        "alternates": [
            {
                "trip": {
                    "summary": {"length": 528.4, "time": 30200},
                    "legs": [
                        {
                            "shape": shape2,
                            "summary": {"length": 528.4, "time": 30200},
                            "maneuvers": [
                                {"street_names": ["NH 79"], "length": 528.4, "time": 30200, "type": 1}
                            ],
                        }
                    ],
                }
            }
        ],
    }


class HttpClientResilienceTests(TestCase):
    def test_polyline6_roundtrip(self) -> None:
        pts = [(11.0168, 76.9558), (11.6643, 78.1460), (13.0827, 80.2707)]
        encoded = _encode_polyline6(pts)
        decoded = decode_polyline6(encoded)
        self.assertEqual(len(decoded), 3)
        self.assertAlmostEqual(decoded[0][0], 76.9558, places=5)
        self.assertAlmostEqual(decoded[0][1], 11.0168, places=5)
        self.assertAlmostEqual(decoded[2][0], 80.2707, places=5)
        self.assertAlmostEqual(decoded[2][1], 13.0827, places=5)

    def test_parse_retry_after_seconds(self) -> None:
        self.assertEqual(parse_retry_after("3"), 3.0)
        self.assertIsNone(parse_retry_after("invalid"))

    def test_does_not_retry_permanent_400(self) -> None:
        mock_fn = MagicMock()
        resp = MagicMock()
        resp.status_code = 400
        resp.headers = {}
        mock_fn.return_value = resp

        with self.assertRaises(HttpClientError) as ctx:
            resilient_request(
                "GET",
                "https://example.test/api",
                request_fn=mock_fn,
                config=RetryConfig(max_retries=2),
                sleep_fn=lambda _: None,
            )
        self.assertEqual(ctx.exception.kind, "client_error")
        self.assertEqual(mock_fn.call_count, 1)

    def test_retries_transient_503_then_succeeds(self) -> None:
        fail_resp = MagicMock(status_code=503, headers={})
        ok_resp = MagicMock(status_code=200, headers={})
        mock_fn = MagicMock(side_effect=[fail_resp, ok_resp])

        resp, meta = resilient_request(
            "GET",
            "https://example.test/api",
            request_fn=mock_fn,
            config=RetryConfig(max_retries=2),
            sleep_fn=lambda _: None,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(meta["attempts"], 2)

    def test_respects_retry_after_on_429(self) -> None:
        rate_resp = MagicMock(status_code=429, headers={"Retry-After": "1"})
        ok_resp = MagicMock(status_code=200, headers={})
        mock_fn = MagicMock(side_effect=[rate_resp, ok_resp])
        sleeps: list[float] = []

        resp, _ = resilient_request(
            "GET",
            "https://example.test/api",
            request_fn=mock_fn,
            config=RetryConfig(max_retries=1, max_delay_seconds=5.0),
            sleep_fn=sleeps.append,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(sleeps, [1.0])


class TruckRoutingAcceptanceTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()
        self.shape_a = _encode_polyline6([(11.0168, 76.9558), (11.6643, 78.1460), (13.0827, 80.2707)])
        self.shape_b = _encode_polyline6([(11.0168, 76.9558), (12.2253, 79.0747), (13.0827, 80.2707)])

    def _base_payload(self, *, height_m: float = 4.0, gvw_kg: float = 25000.0) -> dict:
        return {
            "journey_id": str(uuid.uuid4()),
            "origin": {
                "id": "coimbatore",
                "name": "Coimbatore, Tamil Nadu",
                "latitude": 11.0168,
                "longitude": 76.9558,
            },
            "destination": {
                "id": "chennai",
                "name": "Chennai, Tamil Nadu",
                "latitude": 13.0827,
                "longitude": 80.2707,
            },
            "departure_datetime": "2026-12-20T09:00:00+05:30",
            "departure_timezone": "Asia/Kolkata",
            "load_weight_lb": round(gvw_kg * 2.20462, 1),
            "truck_profile": {
                "truck_type": "semi_trailer",
                "height_m": height_m,
                "width_m": 2.5,
                "length_m": 12.0,
                "tare_weight_kg": 9000.0,
                "payload_capacity_kg": 25000.0,
                "actual_payload_kg": gvw_kg - 9000.0,
                "gross_weight_kg": gvw_kg,
                "axle_count": 5,
                "max_axle_load_kg": 10000.0,
                "is_loaded": True,
            },
        }

    def test_valhalla_truck_options_conversion(self) -> None:
        opts = build_valhalla_truck_options(
            {
                "height_m": 4.2,
                "width_m": 2.55,
                "length_m": 13.5,
                "effective_gvw_kg": 28500.0,
                "max_axle_load_kg": 10500.0,
                "axle_count": 5,
            }
        )
        self.assertEqual(opts["height"], 4.2)
        self.assertEqual(opts["width"], 2.55)
        self.assertEqual(opts["length"], 13.5)
        self.assertEqual(opts["weight"], 28.5)
        self.assertEqual(opts["axle_load"], 10.5)
        self.assertEqual(opts["axle_count"], 5)

    @override_settings(ROUTING_PROVIDER="valhalla")
    @patch("routes.views.fetch_restrictions_for_routes")
    @patch("routes.services.valhalla_service.requests.post")
    def test_scenario_a_coimbatore_to_chennai_valhalla_truck_routing(
        self, mock_valhalla_post: MagicMock, mock_overpass: MagicMock
    ) -> None:
        resp = MagicMock(status_code=200, headers={})
        resp.json.return_value = _sample_valhalla_response(self.shape_a, self.shape_b)
        mock_valhalla_post.return_value = resp
        mock_overpass.return_value = [
            {
                "type": "way",
                "id": 101,
                "lat": 11.6643,
                "lon": 78.1460,
                "tags": {"name": "Salem Bridge", "bridge": "yes", "maxheight": "4.8", "maxweight": "40"},
            }
        ]

        res = self.client.post("/api/v1/routes/generate/", self._base_payload(), format="json")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["routing_provider"], "valhalla")
        self.assertEqual(body["routing_mode"], "truck")
        self.assertEqual(body["restriction_verification_status"], "VERIFIED_COMPATIBLE")
        self.assertIn("request_id", body)
        self.assertIn("processing_metadata", body)
        self.assertEqual(len(body["routes"]), 2)
        self.assertEqual(body["recommended_route_id"], body["routes"][0]["route_id"])

        # Verify DB persistence
        db_route = Route.objects.get(route_id=body["routes"][0]["route_id"])
        self.assertEqual(db_route.provider, "valhalla")
        self.assertEqual(db_route.routing_mode, "truck")

    @override_settings(ROUTING_PROVIDER="valhalla")
    @patch("routes.views.fetch_restrictions_for_routes")
    @patch("routes.services.valhalla_service.requests.post")
    def test_scenario_b_height_violation_excludes_route(
        self, mock_valhalla_post: MagicMock, mock_overpass: MagicMock
    ) -> None:
        resp = MagicMock(status_code=200, headers={})
        resp.json.return_value = _sample_valhalla_response(self.shape_a, self.shape_b)
        mock_valhalla_post.return_value = resp
        # Route A passes near (11.6643, 78.1460) which has maxheight=3.8m < truck 4.3m
        mock_overpass.return_value = [
            {
                "type": "way",
                "id": 202,
                "lat": 11.6643,
                "lon": 78.1460,
                "tags": {"name": "Low Underpass", "bridge": "yes", "maxheight": "3.8"},
            }
        ]

        res = self.client.post(
            "/api/v1/routes/generate/", self._base_payload(height_m=4.3), format="json"
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["routes"][0]["restriction_verification_status"], "CONFIRMED_INCOMPATIBLE")
        self.assertEqual(body["recommended_route_id"], body["routes"][1]["route_id"])

    @override_settings(ROUTING_PROVIDER="valhalla")
    @patch("routes.views.fetch_restrictions_for_routes")
    @patch("routes.services.valhalla_service.requests.post")
    def test_scenario_c_and_f_weight_violation_on_all_routes_returns_no_compatible(
        self, mock_valhalla_post: MagicMock, mock_overpass: MagicMock
    ) -> None:
        resp = MagicMock(status_code=200, headers={})
        resp.json.return_value = _sample_valhalla_response(self.shape_a, self.shape_b)
        mock_valhalla_post.return_value = resp
        # Origin (11.0168, 76.9558) is shared by both routes -> maxweight 18t < 32t truck
        mock_overpass.return_value = [
            {
                "type": "way",
                "id": 303,
                "lat": 11.0168,
                "lon": 76.9558,
                "tags": {"name": "Weak Culvert", "maxweight": "18"},
            }
        ]

        res = self.client.post(
            "/api/v1/routes/generate/", self._base_payload(gvw_kg=32000.0), format="json"
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "no_compatible_route")
        self.assertIsNone(body["recommended_route_id"])

    @override_settings(ROUTING_PROVIDER="valhalla")
    @patch("routes.views.fetch_restrictions_for_routes")
    @patch("routes.services.valhalla_service.requests.post")
    def test_scenario_d_incomplete_restrictions_marked_unknown(
        self, mock_valhalla_post: MagicMock, mock_overpass: MagicMock
    ) -> None:
        resp = MagicMock(status_code=200, headers={})
        resp.json.return_value = _sample_valhalla_response(self.shape_a, self.shape_b)
        mock_valhalla_post.return_value = resp
        mock_overpass.return_value = []

        res = self.client.post("/api/v1/routes/generate/", self._base_payload(), format="json")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["restriction_verification_status"], "UNKNOWN")

    @override_settings(ROUTING_PROVIDER="valhalla")
    @patch("routes.services.osrm_service.requests.get")
    @patch("routes.services.valhalla_service.requests.post", side_effect=requests.Timeout("timed out"))
    def test_scenario_e_valhalla_timeout_falls_back_to_osrm_with_warning(
        self, _mock_valhalla: MagicMock, mock_osrm_get: MagicMock
    ) -> None:
        osrm_resp = MagicMock(status_code=200, headers={})
        osrm_resp.json.return_value = {
            "code": "Ok",
            "routes": [
                {
                    "distance": 510000.0,
                    "duration": 31000.0,
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[76.9558, 11.0168], [80.2707, 13.0827]],
                    },
                    "legs": [{"summary": "NH544", "steps": []}],
                }
            ],
        }
        mock_osrm_get.return_value = osrm_resp

        with patch("routes.views.fetch_restrictions_for_routes", return_value=[]):
            res = self.client.post("/api/v1/routes/generate/", self._base_payload(), format="json")

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["routing_provider"], "osrm")
        self.assertEqual(body["routing_mode"], "standard_driving")
        self.assertTrue(any("standard driving fallback" in w for w in body["warnings"]))
