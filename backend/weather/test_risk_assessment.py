"""Module 06 unit and persistence tests for centralized Risk Assessment Engine."""
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from rest_framework import status
from rest_framework.test import APIClient

from restrictions.test_e2e_integration import _http_get_router
from weather.models import WeatherAnalysis
from weather.services.risk_assessment_service import assess_route_risk


def _analyzed_route(
    *,
    overall_risk_level: str = "Low",
    avg_score: float = 10.0,
    eligible: bool = True,
    reasons: list[str] | None = None,
    advisory_factors: list[str] | None = None,
) -> dict:
    return {
        "route_id": "r1",
        "route_name": "Route A",
        "risk_summary": {
            "overall_risk_level": overall_risk_level,
            "average_risk_score": avg_score,
            "severe_risk_miles": 0.0,
            "high_risk_miles": 0.0,
            "no_travel_miles": 0.0 if eligible else 10.0,
            "weather_eligible": eligible,
            "eligible": eligible,
        },
        "checkpoints": [
            {
                "checkpoint_index": 0,
                "risk": {
                    "risk_level": overall_risk_level,
                    "risk_score": avg_score,
                    "reasons": reasons or ["Clear conditions within safe thresholds"],
                    "advisory_factors": advisory_factors or [],
                },
            }
        ],
    }


def _restriction_eval(
    *,
    status_val: str = "COMPATIBLE",
    eligible: bool = True,
    coverage: str = "PARTIAL",
    findings: list[dict] | None = None,
) -> dict:
    f_list = findings or []
    return {
        "route_id": "r1",
        "route_name": "Route A",
        "status": status_val,
        "eligible_for_truck": eligible,
        "data_coverage": coverage,
        "coverage_notice": "Test coverage notice.",
        "violation_count": sum(1 for f in f_list if f["status"] == "VIOLATION"),
        "warning_count": sum(1 for f in f_list if f["status"] == "WARNING"),
        "compatible_count": sum(1 for f in f_list if f["status"] == "COMPATIBLE"),
        "unknown_count": sum(1 for f in f_list if f["status"] == "UNKNOWN"),
        "findings": f_list,
    }


class RiskAssessmentUnitTests(SimpleTestCase):
    """Verify Module 06 combined risk classification, eligibility, and data quality rules."""

    def test_compatible_truck_and_low_weather_risk(self) -> None:
        res = assess_route_risk(
            analyzed_route=_analyzed_route(overall_risk_level="Low", avg_score=10.0),
            restriction_eval=_restriction_eval(status_val="COMPATIBLE", eligible=True),
        )
        self.assertEqual(res["overall_risk_level"], "LOW")
        self.assertEqual(res["eligibility"], "ELIGIBLE")
        self.assertEqual(res["truck_compatibility"]["status"], "COMPATIBLE")
        self.assertFalse(res["truck_certified"])

    def test_confirmed_height_violation_marks_ineligible_and_critical(self) -> None:
        res = assess_route_risk(
            analyzed_route=_analyzed_route(overall_risk_level="Low", avg_score=10.0),
            restriction_eval=_restriction_eval(
                status_val="VIOLATION",
                eligible=False,
                findings=[
                    {
                        "restriction_type": "LOW_CLEARANCE_BRIDGE",
                        "status": "VIOLATION",
                        "severity": "CRITICAL",
                        "message": "Truck height exceeds bridge clearance.",
                    }
                ],
            ),
        )
        self.assertEqual(res["overall_risk_level"], "CRITICAL")
        self.assertEqual(res["eligibility"], "INELIGIBLE")
        self.assertEqual(res["risk_score"], 100.0)

    def test_confirmed_weight_and_multiple_violations(self) -> None:
        res = assess_route_risk(
            analyzed_route=_analyzed_route(overall_risk_level="Low", avg_score=10.0),
            restriction_eval=_restriction_eval(
                status_val="VIOLATION",
                eligible=False,
                findings=[
                    {"restriction_type": "MAX_WEIGHT", "status": "VIOLATION", "severity": "CRITICAL", "message": "Over weight"},
                    {"restriction_type": "MAX_WIDTH", "status": "VIOLATION", "severity": "CRITICAL", "message": "Over width"},
                ],
            ),
        )
        self.assertEqual(res["eligibility"], "INELIGIBLE")
        self.assertEqual(res["truck_compatibility"]["violation_count"], 2)
        self.assertIn("Over weight", res["reasons"])
        self.assertIn("Over width", res["reasons"])

    def test_high_weather_risk_and_mixed_conditions(self) -> None:
        res_high = assess_route_risk(
            analyzed_route=_analyzed_route(
                overall_risk_level="High", avg_score=60.0, reasons=["High wind (40 mph)"]
            ),
            restriction_eval=_restriction_eval(status_val="COMPATIBLE", eligible=True),
        )
        self.assertEqual(res_high["overall_risk_level"], "HIGH")
        self.assertEqual(res_high["eligibility"], "ELIGIBLE")

        res_mixed = assess_route_risk(
            analyzed_route=_analyzed_route(
                overall_risk_level="Moderate", avg_score=35.0, reasons=["Moderate wind (28 mph)"]
            ),
            restriction_eval=_restriction_eval(
                status_val="WARNING",
                eligible=True,
                findings=[
                    {"restriction_type": "NARROW_ROAD", "status": "WARNING", "severity": "MODERATE", "message": "Narrow road"}
                ],
            ),
        )
        self.assertEqual(res_mixed["overall_risk_level"], "MEDIUM")
        self.assertEqual(res_mixed["road_hazard_risk"]["level"], "MEDIUM")

    def test_missing_weather_and_unknown_restrictions_never_safe(self) -> None:
        res = assess_route_risk(
            analyzed_route=None,
            restriction_eval=_restriction_eval(status_val="UNKNOWN", coverage="UNKNOWN"),
            weather_available=False,
        )
        self.assertEqual(res["overall_risk_level"], "UNKNOWN")
        self.assertIsNone(res["risk_score"])
        self.assertEqual(res["data_coverage"]["status"], "UNKNOWN")


class RiskAssessmentPersistenceTests(TestCase):
    """Verify Module 06 assessment persists to WeatherAnalysis and handles provider outages."""

    def setUp(self) -> None:
        self.client = APIClient()
        cache.clear()

    @patch("restrictions.services.osm_restriction_provider.requests.post")
    @patch("requests.get")
    def test_overpass_unavailable_persists_partial_unknown_assessment(
        self, mock_get: MagicMock, mock_overpass: MagicMock
    ) -> None:
        mock_get.side_effect = _http_get_router(num_routes=2)
        mock_overpass.return_value = MagicMock(status_code=503)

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
        self.client.post(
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
        resp = self.client.post(
            "/api/v1/weather/analyze/",
            data={"journey_id": journey["journey_id"], "interval_miles": 50},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ra = resp.json()["routes"][0]["risk_assessment"]
        self.assertEqual(ra["data_coverage"]["restrictions_coverage"], "UNKNOWN")
        self.assertEqual(ra["data_coverage"]["status"], "PARTIAL")

        saved = WeatherAnalysis.objects.filter(journey_id=journey["journey_id"]).first()
        self.assertIsNotNone(saved)
        self.assertEqual(saved.combined_assessment["eligibility"], "ELIGIBLE")
