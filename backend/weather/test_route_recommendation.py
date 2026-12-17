"""Module 07 unit and persistence tests for Intelligent Route Recommendation Engine."""
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from rest_framework import status
from rest_framework.test import APIClient

from restrictions.test_e2e_integration import _http_get_router
from weather.models import RouteRecommendation
from weather.services.route_recommendation_service import recommend_route_from_assessments


def _candidate(
    route_id: str,
    route_name: str,
    *,
    distance_km: float = 200.0,
    duration_seconds: float = 10800.0,
    duration_formatted: str = "3h",
    overall_risk: str = "LOW",
    weather_level: str = "LOW",
    truck_status: str = "COMPATIBLE",
    hazard_level: str = "LOW",
    eligibility: str = "ELIGIBLE",
    data_coverage: str = "COMPLETE",
    rest_coverage: str = "COMPLETE",
    risk_score: float | None = 10.0,
    reasons: list[str] | None = None,
) -> dict:
    return {
        "route_id": route_id,
        "route_name": route_name,
        "distance_km": distance_km,
        "duration_seconds": duration_seconds,
        "duration_formatted": duration_formatted,
        "risk_assessment": {
            "overall_risk_level": overall_risk,
            "eligibility": eligibility,
            "risk_score": risk_score,
            "weather_risk": {
                "level": weather_level,
                "score": risk_score,
                "reasons": reasons or [],
                "advisory_factors": [],
            },
            "truck_compatibility": {
                "status": truck_status,
                "eligible": eligibility == "ELIGIBLE",
                "violation_count": 1 if truck_status == "VIOLATION" else 0,
                "warning_count": 1 if truck_status == "WARNING" else 0,
                "compatible_count": 1 if truck_status == "COMPATIBLE" else 0,
                "unknown_count": 1 if truck_status == "UNKNOWN" else 0,
            },
            "road_hazard_risk": {
                "level": hazard_level,
                "hazard_count": 0,
                "hazards": [],
            },
            "data_coverage": {
                "status": data_coverage,
                "weather_available": weather_level != "UNKNOWN",
                "restrictions_coverage": rest_coverage,
                "notice": "",
            },
            "reasons": reasons or [],
            "warnings": [],
        },
    }


class RouteRecommendationUnitTests(SimpleTestCase):
    """Verify deterministic Module 07 ranking, eligibility, and explanations."""

    def test_shortest_route_violation_excludes_it_in_favor_of_longer_eligible(self) -> None:
        routes = [
            _candidate(
                "r-short",
                "Route A",
                distance_km=120.0,
                duration_seconds=7200.0,
                overall_risk="CRITICAL",
                truck_status="VIOLATION",
                eligibility="INELIGIBLE",
                risk_score=100.0,
                reasons=["Truck height exceeds bridge clearance."],
            ),
            _candidate(
                "r-long",
                "Route B",
                distance_km=165.0,
                duration_seconds=9000.0,
                overall_risk="LOW",
                truck_status="COMPATIBLE",
                eligibility="ELIGIBLE",
                risk_score=10.0,
            ),
        ]
        rec = recommend_route_from_assessments(routes)
        self.assertEqual(rec["recommended_route_id"], "r-long")
        self.assertEqual(rec["recommendation_status"], "RECOMMENDED")
        self.assertEqual(rec["confidence"], "HIGH")
        self.assertFalse(rec["no_suitable_route"])
        self.assertEqual(rec["rejected_routes"][0]["route_id"], "r-short")
        self.assertEqual(rec["rejected_routes"][0]["eligibility"], "INELIGIBLE")

    def test_two_eligible_routes_with_different_weather_risks(self) -> None:
        routes = [
            _candidate("r1", "Route A", overall_risk="HIGH", weather_level="HIGH", risk_score=65.0),
            _candidate("r2", "Route B", overall_risk="LOW", weather_level="LOW", risk_score=12.0),
        ]
        rec = recommend_route_from_assessments(routes)
        self.assertEqual(rec["recommended_route_id"], "r2")
        self.assertEqual(rec["rejected_routes"][0]["route_id"], "r1")

    def test_unknown_restriction_data_reduces_confidence_and_never_claims_safe(self) -> None:
        routes = [
            _candidate(
                "r1",
                "Route A",
                truck_status="UNKNOWN",
                data_coverage="PARTIAL",
                rest_coverage="UNKNOWN",
            )
        ]
        rec = recommend_route_from_assessments(routes)
        self.assertEqual(rec["recommended_route_id"], "r1")
        self.assertEqual(rec["recommendation_status"], "RECOMMENDED_WITH_CAUTION")
        self.assertEqual(rec["confidence"], "LOW")
        self.assertTrue(len(rec["unknown_info"]) > 0)

    def test_all_routes_ineligible_returns_no_suitable_route(self) -> None:
        routes = [
            _candidate("r1", "Route A", overall_risk="CRITICAL", truck_status="VIOLATION", eligibility="INELIGIBLE", reasons=["Over height"]),
            _candidate("r2", "Route B", overall_risk="CRITICAL", weather_level="CRITICAL", eligibility="INELIGIBLE", reasons=["No Travel wind"]),
        ]
        rec = recommend_route_from_assessments(routes)
        self.assertIsNone(rec["recommended_route_id"])
        self.assertEqual(rec["recommendation_status"], "NO_SUITABLE_ROUTE")
        self.assertTrue(rec["no_suitable_route"])
        self.assertIn("Modify your truck profile", rec["reason"])

    def test_equal_risk_routes_tie_break_by_duration_and_distance(self) -> None:
        routes = [
            _candidate("r1", "Route A", distance_km=240.0, duration_seconds=12000.0, duration_formatted="3h 20m"),
            _candidate("r2", "Route B", distance_km=195.0, duration_seconds=10000.0, duration_formatted="2h 47m"),
        ]
        rec = recommend_route_from_assessments(routes)
        self.assertEqual(rec["recommended_route_id"], "r2")


class RouteRecommendationPersistenceTests(TestCase):
    """Verify Module 07 persistence, retrieval, retry idempotency, and provider outages."""

    def setUp(self) -> None:
        self.client = APIClient()
        cache.clear()

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_recommendation_persisted_retrieved_and_idempotent_on_retry(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=2)
        mock_overpass.return_value = MagicMock(status_code=503)  # Overpass unavailable

        val_resp = self.client.post(
            "/api/v1/journeys/validate/",
            data={
                "origin": {"id": "o1", "name": "Bengaluru", "latitude": 12.9716, "longitude": 77.5946},
                "destination": {"id": "d1", "name": "Chennai", "latitude": 13.0827, "longitude": 80.2707},
                "departure_datetime": "2026-12-20T08:00:00+05:30",
                "departure_timezone": "Asia/Kolkata",
                "truck_profile": {
                    "truck_type": "semi_trailer",
                    "height_m": 4.0,
                    "width_m": 2.5,
                    "length_m": 16.0,
                    "tare_weight_kg": 8000,
                    "payload_capacity_kg": 22000,
                    "actual_payload_kg": 12000,
                    "axle_count": 5,
                    "is_loaded": True,
                },
            },
            format="json",
        )
        journey = val_resp.json()["journey"]
        jid = journey["journey_id"]
        self.client.post(
            "/api/v1/routes/generate/",
            data={
                "journey_id": jid,
                "origin": journey["origin"],
                "destination": journey["destination"],
                "departure_datetime": journey["departure_datetime"],
                "departure_timezone": journey["departure_timezone"],
                "load_weight_lb": journey["load_weight_lb"],
                "truck_profile": journey["truck_profile"],
            },
            format="json",
        )

        resp1 = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": jid, "interval_miles": 50},
            format="json",
        )
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.assertEqual(resp1.json()["recommendation"]["recommendation_status"], "RECOMMENDED_WITH_CAUTION")
        self.assertEqual(RouteRecommendation.objects.filter(journey_id=jid).count(), 1)

        # Clear cache and retry: must not create duplicate RouteRecommendation rows
        cache.clear()
        resp2 = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": jid, "interval_miles": 50},
            format="json",
        )
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.assertEqual(RouteRecommendation.objects.filter(journey_id=jid).count(), 1)

        # Retrieve from DB via journey analysis endpoint
        saved = self.client.get(f"/api/v1/journeys/{jid}/analysis/")
        self.assertEqual(saved.status_code, status.HTTP_200_OK)
        self.assertEqual(
            saved.json()["recommendation"]["recommendation_status"],
            "RECOMMENDED_WITH_CAUTION",
        )
        self.assertEqual(len(saved.json()["recommendation"]["ranked_routes"]), 2)
