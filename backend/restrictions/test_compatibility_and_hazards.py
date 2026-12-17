"""Phase 6 tests for TruckCompatibilityService, RoadHazardService, and RouteSafetyService."""
from unittest.mock import patch
import uuid

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from restrictions.models import RoadHazardFinding
from restrictions.services.road_hazard_service import RoadHazardService
from restrictions.services.truck_compatibility_service import TruckCompatibilityService
from weather.services.route_safety_service import RouteSafetyService


class CompatibilityAndHazardUnitTests(TestCase):
    def setUp(self) -> None:
        self.route = {
            "route_id": "test-route-a",
            "route_name": "Route A",
            "geometry": {
                "type": "LineString",
                "coordinates": [[76.9558, 11.0168], [77.5, 11.5], [78.1460, 11.6643]],
            },
            "steps": [{"road_name": "NH544"}, {"road_name": "Bypass"}, {"road_name": "NH48"}],
        }
        self.truck = {
            "height_m": 4.1,
            "width_m": 2.5,
            "length_m": 12.0,
            "effective_gvw_kg": 25000.0,
            "max_axle_load_kg": 10000.0,
            "dimensions_specified": True,
        }

    def test_01_height_exceeds_bridge_clearance(self) -> None:
        elements = [
            {"type": "way", "id": 1, "lat": 11.5, "lon": 77.5, "tags": {"bridge": "yes", "maxheight": "3.8", "name": "Old Bridge"}}
        ]
        res = TruckCompatibilityService.evaluate(route=self.route, truck_profile=self.truck, raw_elements=elements)
        self.assertEqual(res["verification_status"], "CONFIRMED_INCOMPATIBLE")
        self.assertFalse(res["eligible_for_truck"])
        self.assertEqual(res["incompatible_segments"], 1)

    def test_02_width_exceeds_road_limit(self) -> None:
        elements = [
            {"type": "way", "id": 2, "lat": 11.5, "lon": 77.5, "tags": {"maxwidth": "2.2", "name": "Narrow Gate"}}
        ]
        res = TruckCompatibilityService.evaluate(route=self.route, truck_profile=self.truck, raw_elements=elements)
        self.assertEqual(res["verification_status"], "CONFIRMED_INCOMPATIBLE")
        self.assertEqual(res["incompatible_segments"], 1)

    def test_03_weight_exceeds_road_limit(self) -> None:
        elements = [
            {"type": "way", "id": 3, "lat": 11.5, "lon": 77.5, "tags": {"maxweight": "20", "name": "Weak Bridge"}}
        ]
        res = TruckCompatibilityService.evaluate(route=self.route, truck_profile=self.truck, raw_elements=elements)
        self.assertEqual(res["verification_status"], "CONFIRMED_INCOMPATIBLE")
        self.assertEqual(res["incompatible_segments"], 1)

    def test_04_and_05_compatible_with_missing_segments_counted_unknown(self) -> None:
        elements = [
            {"type": "way", "id": 4, "lat": 11.5, "lon": 77.5, "tags": {"maxheight": "4.8", "maxweight": "40", "name": "NH544 Flyover"}}
        ]
        res = TruckCompatibilityService.evaluate(route=self.route, truck_profile=self.truck, raw_elements=elements)
        self.assertEqual(res["verification_status"], "VERIFIED_COMPATIBLE")
        self.assertTrue(res["eligible_for_truck"])
        self.assertGreaterEqual(res["verified_segments"], 1)
        self.assertGreaterEqual(res["unknown_segments"], 1)

    def test_06_overpass_unavailable_returns_data_unavailable(self) -> None:
        res = TruckCompatibilityService.evaluate(
            route=self.route,
            truck_profile=self.truck,
            raw_elements=[],
            provider_available=False,
            provider_error="Overpass timed out",
        )
        self.assertEqual(res["verification_status"], "DATA_UNAVAILABLE")
        self.assertEqual(res["unknown_segments"], 3)

    def test_07_no_hazards_in_checked_coverage_returns_verified_zero(self) -> None:
        haz = RoadHazardService.evaluate_route_hazards(route=self.route, raw_elements=[], provider_available=True)
        self.assertEqual(haz["status"], "VERIFIED")
        self.assertEqual(haz["unique_hazard_count"], 0)
        self.assertTrue(haz["available"])

    def test_08_hazards_detected_and_deduplicated(self) -> None:
        elements = [
            {"type": "way", "id": 10, "lat": 11.5, "lon": 77.5, "tags": {"highway": "construction", "name": "NH544 Work"}},
            {"type": "way", "id": 10, "lat": 11.5, "lon": 77.5, "tags": {"highway": "construction", "name": "NH544 Work"}},
            {"type": "node", "id": 11, "lat": 11.5, "lon": 77.5, "tags": {"ford": "yes", "name": "Stream Crossing"}},
        ]
        haz = RoadHazardService.evaluate_route_hazards(route=self.route, raw_elements=elements, provider_available=True)
        self.assertEqual(haz["status"], "VERIFIED")
        self.assertEqual(haz["unique_hazard_count"], 2)
        self.assertEqual(haz["level"], "HIGH")
        types = {h["type"] for h in haz["hazards"]}
        self.assertEqual(types, {"CONSTRUCTION", "FLOODING"})
        for h in haz["hazards"]:
            self.assertIn("hazard_id", h)
            self.assertIn("last_updated", h)
            self.assertEqual(h["source"], "osm_overpass")

    def test_09_hazard_provider_unavailable(self) -> None:
        haz = RoadHazardService.evaluate_route_hazards(
            route=self.route,
            raw_elements=[],
            provider_available=False,
            provider_error="Overpass 504",
        )
        self.assertEqual(haz["status"], "DATA_UNAVAILABLE")
        self.assertFalse(haz["available"])

    def test_10_unmatchable_geometry_returns_unknown(self) -> None:
        bad_route = {"route_id": "bad", "route_name": "Bad", "geometry": {"type": "LineString", "coordinates": []}}
        comp = TruckCompatibilityService.evaluate(route=bad_route, truck_profile=self.truck, raw_elements=[])
        haz = RoadHazardService.evaluate_route_hazards(route=bad_route, raw_elements=[], provider_available=True)
        self.assertEqual(comp["verification_status"], "UNKNOWN")
        self.assertEqual(haz["status"], "UNKNOWN")

    def test_route_safety_service_integration_and_weather_analyze_persistence(self) -> None:
        cache.clear()
        client = APIClient()
        jid = str(uuid.uuid4())
        route_payload = {
            **self.route,
            "provider": "valhalla",
            "routing_mode": "truck",
            "distance_meters": 150000.0,
            "distance_km": 150.0,
            "duration_seconds": 10800.0,
            "duration_minutes": 180.0,
            "duration_formatted": "3h",
            "estimated_arrival_datetime": "2026-12-20T12:00:00+05:30",
            "summary": "NH544",
        }
        journey_payload = {
            "journey_id": jid,
            "origin": {"id": "o", "name": "Coimbatore", "latitude": 11.0168, "longitude": 76.9558},
            "destination": {"id": "d", "name": "Salem", "latitude": 11.6643, "longitude": 78.1460},
            "departure_datetime": "2026-12-20T09:00:00+05:30",
            "departure_timezone": "Asia/Kolkata",
            "load_weight_lb": 55000.0,
            "truck_profile": {
                "truck_type": "semi_trailer",
                "height_m": 4.1,
                "width_m": 2.5,
                "length_m": 12.0,
                "tare_weight_kg": 9000.0,
                "payload_capacity_kg": 25000.0,
                "actual_payload_kg": 16000.0,
                "gross_weight_kg": 25000.0,
                "axle_count": 5,
                "max_axle_load_kg": 10000.0,
                "is_loaded": True,
            },
        }
        mock_elements = [
            {"type": "way", "id": 50, "lat": 11.5, "lon": 77.5, "tags": {"maxheight": "4.8", "highway": "construction", "name": "NH544"}}
        ]
        with patch("weather.views.fetch_restrictions_for_routes", return_value=mock_elements), patch(
            "weather.views.fetch_authority_hazards", return_value=([], True)
        ), patch(
            "weather.services.provider.FallbackWeatherProvider.get_checkpoint_forecasts_with_meta",
            return_value=(
                [{"temperature_c": 28.0, "temperature_f": 82.4, "wind_speed_mph": 5.0, "wind_gusts_mph": 8.0, "rain_in_hr": 0.0, "snowfall_in_hr": 0.0, "weather_code": 0}] * 4,
                [],
                {"provider_used": "open_meteo", "fallback_used": False, "provider_status": "OK", "source_attribution": "Open-Meteo", "weather_available": True},
            ),
        ):
            res = client.post(
                "/api/v1/weather/analyze/",
                {"journey_id": jid, "interval_miles": 25, "journey": journey_payload, "routes": [route_payload]},
                format="json",
            )
        self.assertEqual(res.status_code, 200)
        ra = res.json()["routes"][0]["risk_assessment"]
        self.assertEqual(ra["truck_compatibility"]["verification_status"], "VERIFIED_COMPATIBLE")
        self.assertEqual(ra["road_hazard_risk"]["status"], "VERIFIED")
        self.assertEqual(ra["road_hazard_risk"]["unique_hazard_count"], 1)
        self.assertEqual(RoadHazardFinding.objects.filter(route_id="test-route-a").count(), 1)
