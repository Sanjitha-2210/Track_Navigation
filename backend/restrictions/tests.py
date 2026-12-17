"""Automated tests for Module 05 truck restriction intelligence."""
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from rest_framework import status
from rest_framework.test import APIClient

from restrictions.services.geometry_matcher_service import match_restrictions_to_route
from restrictions.services.restriction_evaluator_service import evaluate_route_restrictions
from restrictions.services.tag_parser_service import (
    parse_length_meters,
    parse_osm_tags,
    parse_weight_kg,
)


def _sample_truck(
    *,
    height_m: float = 4.1,
    width_m: float = 2.5,
    length_m: float = 16.5,
    effective_gvw_kg: float = 24000.0,
    max_axle_load_kg: float | None = 8500.0,
) -> dict:
    return {
        "truck_type": "semi_trailer",
        "height_m": height_m,
        "width_m": width_m,
        "length_m": length_m,
        "tare_weight_kg": 8000.0,
        "payload_capacity_kg": 22000.0,
        "actual_payload_kg": max(0.0, effective_gvw_kg - 8000.0),
        "gross_weight_kg": effective_gvw_kg,
        "effective_gvw_kg": effective_gvw_kg,
        "effective_gvw_lb": round(effective_gvw_kg / 0.45359237, 2),
        "axle_count": 5,
        "max_axle_load_kg": max_axle_load_kg,
        "is_loaded": True,
        "dimensions_specified": True,
    }


def _sample_route(route_id: str = "r1", route_name: str = "Route A") -> dict:
    return {
        "route_id": route_id,
        "route_name": route_name,
        "geometry": {
            "type": "LineString",
            "coordinates": [[77.5946, 12.9716], [77.6500, 13.0200], [77.7000, 13.0800]],
        },
    }


class TagParserTests(SimpleTestCase):
    """Verify metric/imperial unit conversion and OSM tag parsing."""

    def test_parse_length_meters(self) -> None:
        self.assertEqual(parse_length_meters("4.2"), 4.2)
        self.assertEqual(parse_length_meters("4.2 m"), 4.2)
        self.assertEqual(parse_length_meters("380 cm"), 3.8)
        self.assertAlmostEqual(parse_length_meters("13'6\""), 4.115, places=3)
        self.assertIsNone(parse_length_meters("none"))
        self.assertIsNone(parse_length_meters("unsigned"))
        self.assertIsNone(parse_length_meters("invalid"))

    def test_parse_weight_kg(self) -> None:
        self.assertEqual(parse_weight_kg("18 t"), 18000.0)
        self.assertEqual(parse_weight_kg("18.5 tonnes"), 18500.0)
        self.assertEqual(parse_weight_kg("15000 kg"), 15000.0)
        self.assertAlmostEqual(parse_weight_kg("22000 lbs"), 9979.03, places=1)
        self.assertIsNone(parse_weight_kg("none"))
        self.assertIsNone(parse_weight_kg("-5 t"))

    def test_parse_osm_tags_preserves_raw_and_flags_unparseable(self) -> None:
        parsed = parse_osm_tags(
            {
                "name": "NH44 Flyover",
                "bridge": "yes",
                "maxheight": "4.0 m",
                "maxheight:physical": "3.8 m",
                "maxweight": "abc",
                "hgv": "no",
            }
        )
        self.assertTrue(parsed["is_bridge"])
        self.assertEqual(parsed["effective_height_limit_m"], 3.8)
        self.assertIsNone(parsed["maxweight_kg"])
        self.assertEqual(parsed["hgv_access"], "no")
        self.assertIn("maxweight=abc", parsed["unparseable_tags"])
        self.assertIn("maxheight:physical", parsed["raw_tags"])


class GeometryAndEvaluationTests(SimpleTestCase):
    """Verify spatial matching and restriction classification."""

    def test_geometry_matcher_respects_tolerance(self) -> None:
        route = _sample_route()
        coords = route["geometry"]["coordinates"]
        near_elem = {"type": "node", "id": 1, "lat": 12.9717, "lon": 77.5947, "tags": {"maxheight": "3.5"}}
        far_elem = {"type": "node", "id": 2, "lat": 13.5000, "lon": 78.2000, "tags": {"maxheight": "3.5"}}
        matched = match_restrictions_to_route([near_elem, far_elem], coords, tolerance_meters=50.0)
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["id"], 1)

    def test_height_bridge_violation(self) -> None:
        res = evaluate_route_restrictions(
            route=_sample_route(),
            truck_profile=_sample_truck(height_m=4.2),
            raw_elements=[
                {
                    "type": "way",
                    "id": 101,
                    "center": {"lat": 12.9716, "lon": 77.5946},
                    "tags": {"name": "Old Rail Bridge", "bridge": "yes", "maxheight": "3.8"},
                }
            ],
        )
        self.assertEqual(res["status"], "VIOLATION")
        self.assertFalse(res["eligible_for_truck"])
        self.assertEqual(res["violation_count"], 1)
        self.assertEqual(res["findings"][0]["restriction_type"], "LOW_CLEARANCE_BRIDGE")

    def test_weight_width_length_axle_and_hgv_violations(self) -> None:
        elements = [
            {
                "type": "way",
                "id": 201,
                "center": {"lat": 12.9716, "lon": 77.5946},
                "tags": {"maxweight": "20 t", "maxwidth": "2.4 m", "maxlength": "15 m"},
            },
            {
                "type": "way",
                "id": 202,
                "center": {"lat": 13.0200, "lon": 77.6500},
                "tags": {"maxaxleload": "7 t", "hgv": "no"},
            },
        ]
        res = evaluate_route_restrictions(
            route=_sample_route(),
            truck_profile=_sample_truck(
                width_m=2.5, length_m=16.5, effective_gvw_kg=24000.0, max_axle_load_kg=8500.0
            ),
            raw_elements=elements,
        )
        self.assertEqual(res["status"], "VIOLATION")
        self.assertFalse(res["eligible_for_truck"])
        self.assertEqual(res["violation_count"], 5)
        types = {f["restriction_type"] for f in res["findings"]}
        self.assertEqual(
            types, {"MAX_WEIGHT", "MAX_WIDTH", "MAX_LENGTH", "AXLE_LOAD", "HGV_PROHIBITED"}
        )

    def test_missing_restriction_data_is_unknown_not_safe(self) -> None:
        res = evaluate_route_restrictions(
            route=_sample_route(),
            truck_profile=_sample_truck(),
            raw_elements=[],
            provider_available=True,
        )
        self.assertEqual(res["status"], "UNKNOWN")
        self.assertEqual(res["data_coverage"], "UNKNOWN")
        self.assertTrue(res["eligible_for_truck"])
        self.assertIn("UNKNOWN", res["coverage_notice"])

    def test_compatible_road_and_advisory_warnings(self) -> None:
        res_compat = evaluate_route_restrictions(
            route=_sample_route(),
            truck_profile=_sample_truck(height_m=3.8, effective_gvw_kg=18000.0),
            raw_elements=[
                {
                    "type": "way",
                    "id": 301,
                    "center": {"lat": 12.9716, "lon": 77.5946},
                    "tags": {"maxheight": "4.5", "maxweight": "25 t"},
                }
            ],
        )
        self.assertEqual(res_compat["status"], "COMPATIBLE")
        self.assertTrue(res_compat["eligible_for_truck"])
        self.assertEqual(res_compat["compatible_count"], 2)

        res_warn = evaluate_route_restrictions(
            route=_sample_route(),
            truck_profile=_sample_truck(height_m=3.8, effective_gvw_kg=18000.0),
            raw_elements=[
                {
                    "type": "way",
                    "id": 302,
                    "center": {"lat": 12.9716, "lon": 77.5946},
                    "tags": {"narrow": "yes", "hazard": "steep_grade"},
                }
            ],
        )
        self.assertEqual(res_warn["status"], "WARNING")
        self.assertTrue(res_warn["eligible_for_truck"])
        self.assertEqual(res_warn["warning_count"], 2)


class RestrictionEndpointTests(TestCase):
    """Verify POST /api/v1/restrictions/analyze/ endpoint with mocked Overpass."""

    def setUp(self) -> None:
        self.client = APIClient()
        cache.clear()

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    def test_endpoint_evaluates_and_caches_routes(self, mock_post: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "elements": [
                {
                    "type": "way",
                    "id": 401,
                    "center": {"lat": 12.9716, "lon": 77.5946},
                    "tags": {"bridge": "yes", "maxheight": "3.9"},
                }
            ]
        }
        mock_post.return_value = mock_resp

        payload = {
            "journey_id": "rest-001",
            "truck_profile": {
                "truck_type": "semi_trailer",
                "height_m": 4.2,
                "width_m": 2.5,
                "length_m": 16.0,
                "tare_weight_kg": 8000,
                "payload_capacity_kg": 22000,
                "actual_payload_kg": 14000,
                "axle_count": 5,
                "is_loaded": True,
            },
            "routes": [_sample_route("r1", "Route A"), _sample_route("r2", "Route B")],
        }
        resp1 = self.client.post("/api/v1/restrictions/analyze/", data=payload, format="json")
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp1.json()["routes"]), 2)
        self.assertEqual(resp1.json()["routes"][0]["status"], "VIOLATION")
        self.assertEqual(mock_post.call_count, 1)

        # Second call hits route-level restriction cache
        resp2 = self.client.post("/api/v1/restrictions/analyze/", data=payload, format="json")
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertEqual(mock_post.call_count, 1)

        # Verify Overpass request sends compatible Accept and User-Agent headers
        _, kwargs = mock_post.call_args
        self.assertIn("*/*", kwargs["headers"]["Accept"])
        self.assertIn("RouteWiseAI", kwargs["headers"]["User-Agent"])

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    def test_overpass_406_and_unavailability_return_502_and_unknown_without_duplicate_warning(
        self, mock_post: MagicMock
    ) -> None:
        mock_post.return_value = MagicMock(status_code=406, text="Not Acceptable")

        payload = {
            "journey_id": "rest-406",
            "truck_profile": {
                "truck_type": "semi_trailer",
                "height_m": 4.2,
                "width_m": 2.5,
                "length_m": 16.0,
                "tare_weight_kg": 8000,
                "payload_capacity_kg": 22000,
                "actual_payload_kg": 14000,
                "axle_count": 5,
                "is_loaded": True,
            },
            "routes": [_sample_route("r1", "Route A")],
        }
        resp = self.client.post("/api/v1/restrictions/analyze/", data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertIn("406", resp.json()["error"]["message"])

        # Combined assessment must keep UNKNOWN coverage and never duplicate the notice in warnings
        rest_unknown = evaluate_route_restrictions(
            route=_sample_route("r1", "Route A"),
            truck_profile=_sample_truck(),
            raw_elements=[],
            provider_available=False,
            provider_error="Road restriction provider returned status 406.",
        )
        from weather.services.risk_assessment_service import assess_route_risk

        ra = assess_route_risk(analyzed_route=None, restriction_eval=rest_unknown, weather_available=False)
        self.assertEqual(ra["data_coverage"]["restrictions_coverage"], "UNKNOWN")
        self.assertNotIn("Road restriction provider returned status 406.", ra["warnings"])

    @patch("restrictions.services.osm_restriction_provider.time.sleep")
    @patch("restrictions.services.osm_restriction_provider.requests.post")
    def test_overpass_502_falls_back_to_secondary_mirror(
        self, mock_post: MagicMock, _mock_sleep: MagicMock
    ) -> None:
        def _mirror_router(url: str, *_args, **_kwargs):
            if "overpass-api.de" in url:
                return MagicMock(status_code=502, text="Bad Gateway")
            return MagicMock(
                status_code=200,
                json=lambda: {
                    "elements": [
                        {
                            "type": "way",
                            "id": 701,
                            "center": {"lat": 12.9716, "lon": 77.5946},
                            "tags": {"bridge": "yes", "maxheight": "3.7"},
                        }
                    ]
                },
            )

        mock_post.side_effect = _mirror_router
        payload = {
            "journey_id": "rest-mirror-001",
            "truck_profile": {
                "truck_type": "semi_trailer",
                "height_m": 4.2,
                "width_m": 2.5,
                "length_m": 16.0,
                "tare_weight_kg": 8000,
                "payload_capacity_kg": 22000,
                "actual_payload_kg": 14000,
                "axle_count": 5,
                "is_loaded": True,
            },
            "routes": [_sample_route("r1", "Route A")],
        }
        resp = self.client.post("/api/v1/restrictions/analyze/", data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["routes"][0]["status"], "VIOLATION")

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    def test_overpass_invalid_json_falls_back_to_next_mirror(
        self, mock_post: MagicMock
    ) -> None:
        def _non_json_then_ok(url: str, *_args, **_kwargs):
            if "overpass-api.de" in url:
                r = MagicMock(status_code=200, text="<html>Busy</html>")
                r.json.side_effect = ValueError("No JSON")
                return r
            return MagicMock(
                status_code=200,
                json=lambda: {
                    "elements": [
                        {
                            "type": "way",
                            "id": 702,
                            "center": {"lat": 12.9716, "lon": 77.5946},
                            "tags": {"maxweight": "12 t"},
                        }
                    ]
                },
            )

        mock_post.side_effect = _non_json_then_ok
        payload = {
            "journey_id": "rest-nonjson-001",
            "truck_profile": {
                "truck_type": "semi_trailer",
                "height_m": 4.0,
                "width_m": 2.5,
                "length_m": 16.0,
                "tare_weight_kg": 8000,
                "payload_capacity_kg": 22000,
                "actual_payload_kg": 14000,
                "axle_count": 5,
                "is_loaded": True,
            },
            "routes": [_sample_route("r1", "Route A")],
        }
        resp = self.client.post("/api/v1/restrictions/analyze/", data=payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.json()["routes"][0]["status"], "VIOLATION")
