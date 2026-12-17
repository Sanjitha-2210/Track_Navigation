"""Automated tests for /api/v1/journeys/validate/."""
from datetime import datetime, timedelta, timezone
import uuid

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient


def _future_iso(hours: int = 24) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def _valid_payload() -> dict:
    return {
        "origin": {
            "id": "here:origin:coimbatore",
            "name": "Coimbatore",
            "address": "Coimbatore, Tamil Nadu, India",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "country": "India",
            "latitude": 11.0168,
            "longitude": 76.9558,
        },
        "destination": {
            "id": "here:dest:chennai",
            "name": "Chennai",
            "address": "Chennai, Tamil Nadu, India",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "country": "India",
            "latitude": 13.0827,
            "longitude": 80.2707,
        },
        "departure_datetime": _future_iso(48),
        "departure_timezone": "Asia/Kolkata",
        "load_weight_lb": 35000,
    }


class JourneyValidationEndpointTests(TestCase):
    """Verify authoritative backend validation for journey requests."""

    def setUp(self) -> None:
        self.client = APIClient()

    def test_valid_journey_returns_confirmation_with_uuid(self) -> None:
        response = self.client.post(
            "/api/v1/journeys/validate/", data=_valid_payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["next_step"], "route_generation")
        journey = body["journey"]
        self.assertEqual(journey["validation_status"], "valid")
        self.assertEqual(journey["load_weight_lb"], 35000)
        self.assertEqual(journey["departure_timezone"], "Asia/Kolkata")
        # Verify UUID format
        parsed_uuid = uuid.UUID(journey["journey_id"])
        self.assertEqual(str(parsed_uuid), journey["journey_id"])

    def test_missing_origin_returns_400(self) -> None:
        payload = _valid_payload()
        del payload["origin"]
        response = self.client.post(
            "/api/v1/journeys/validate/", data=payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("origin", response.json()["error"]["fields"])

    def test_missing_destination_returns_400(self) -> None:
        payload = _valid_payload()
        del payload["destination"]
        response = self.client.post(
            "/api/v1/journeys/validate/", data=payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("destination", response.json()["error"]["fields"])

    def test_invalid_coordinates_return_400(self) -> None:
        payload = _valid_payload()
        payload["origin"]["latitude"] = 95.0
        response = self.client.post(
            "/api/v1/journeys/validate/", data=payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        payload2 = _valid_payload()
        payload2["destination"]["longitude"] = -181.0
        response2 = self.client.post(
            "/api/v1/journeys/validate/", data=payload2, format="json"
        )
        self.assertEqual(response2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_identical_locations_return_400(self) -> None:
        payload = _valid_payload()
        payload["destination"] = dict(payload["origin"])
        response = self.client.post(
            "/api/v1/journeys/validate/", data=payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("destination", response.json()["error"]["fields"])

    def test_past_departure_returns_400(self) -> None:
        payload = _valid_payload()
        payload["departure_datetime"] = (
            datetime.now(timezone.utc) - timedelta(hours=2)
        ).isoformat()
        response = self.client.post(
            "/api/v1/journeys/validate/", data=payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("departure_datetime", response.json()["error"]["fields"])

    def test_invalid_datetime_returns_400(self) -> None:
        payload = _valid_payload()
        payload["departure_datetime"] = "not-a-datetime"
        response = self.client.post(
            "/api/v1/journeys/validate/", data=payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("departure_datetime", response.json()["error"]["fields"])

    def test_invalid_timezone_returns_400(self) -> None:
        payload = _valid_payload()
        payload["departure_timezone"] = "Invalid/Zone_XYZ"
        response = self.client.post(
            "/api/v1/journeys/validate/", data=payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("departure_timezone", response.json()["error"]["fields"])

    def test_zero_negative_and_invalid_load_return_400(self) -> None:
        for bad_weight in (0, -5000, "heavy"):
            payload = _valid_payload()
            payload["load_weight_lb"] = bad_weight
            response = self.client.post(
                "/api/v1/journeys/validate/", data=payload, format="json"
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("load_weight_lb", response.json()["error"]["fields"])

    def test_empty_payload_returns_400_with_missing_fields(self) -> None:
        response = self.client.post(
            "/api/v1/journeys/validate/", data={}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        fields = response.json()["error"]["fields"]
        for key in (
            "origin",
            "destination",
            "departure_datetime",
            "departure_timezone",
            "load_weight_lb",
        ):
            self.assertIn(key, fields)

    def test_loaded_truck_profile_calculates_effective_gvw(self) -> None:
        payload = _valid_payload()
        del payload["load_weight_lb"]
        payload["truck_profile"] = {
            "truck_type": "semi_trailer",
            "height_m": 4.1,
            "width_m": 2.5,
            "length_m": 16.5,
            "tare_weight_kg": 8000,
            "payload_capacity_kg": 22000,
            "actual_payload_kg": 15000,
            "axle_count": 5,
            "max_axle_load_kg": 8500,
            "is_loaded": True,
        }
        response = self.client.post(
            "/api/v1/journeys/validate/", data=payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        journey = response.json()["journey"]
        tp = journey["truck_profile"]
        self.assertEqual(tp["effective_gvw_kg"], 23000.0)
        self.assertTrue(tp["dimensions_specified"])
        self.assertAlmostEqual(journey["load_weight_lb"], 23000.0 / 0.45359237, places=1)

    def test_unloaded_truck_profile_uses_tare_weight(self) -> None:
        payload = _valid_payload()
        del payload["load_weight_lb"]
        payload["truck_profile"] = {
            "truck_type": "rigid_3_axle",
            "height_m": 3.6,
            "width_m": 2.4,
            "length_m": 10.0,
            "tare_weight_kg": 7500,
            "payload_capacity_kg": 14000,
            "actual_payload_kg": 0,
            "axle_count": 3,
            "is_loaded": False,
        }
        response = self.client.post(
            "/api/v1/journeys/validate/", data=payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        tp = response.json()["journey"]["truck_profile"]
        self.assertEqual(tp["effective_gvw_kg"], 7500.0)
        self.assertFalse(tp["is_loaded"])

    def test_invalid_truck_profile_constraints_return_400(self) -> None:
        base_tp = {
            "truck_type": "semi_trailer",
            "height_m": 4.0,
            "width_m": 2.5,
            "length_m": 15.0,
            "tare_weight_kg": 8000,
            "payload_capacity_kg": 20000,
            "actual_payload_kg": 10000,
            "axle_count": 4,
            "is_loaded": True,
        }

        # Payload exceeds capacity
        p1 = _valid_payload()
        p1["truck_profile"] = {**base_tp, "actual_payload_kg": 25000}
        self.assertEqual(
            self.client.post("/api/v1/journeys/validate/", data=p1, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Unloaded with non-zero payload
        p2 = _valid_payload()
        p2["truck_profile"] = {**base_tp, "is_loaded": False, "actual_payload_kg": 5000}
        self.assertEqual(
            self.client.post("/api/v1/journeys/validate/", data=p2, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Contradictory explicit GVW
        p3 = _valid_payload()
        p3["truck_profile"] = {**base_tp, "gross_weight_kg": 40000}
        self.assertEqual(
            self.client.post("/api/v1/journeys/validate/", data=p3, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Out-of-bounds height
        p4 = _valid_payload()
        p4["truck_profile"] = {**base_tp, "height_m": 0.2}
        self.assertEqual(
            self.client.post("/api/v1/journeys/validate/", data=p4, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Max axle load > GVW
        p5 = _valid_payload()
        p5["truck_profile"] = {**base_tp, "max_axle_load_kg": 25000}
        self.assertEqual(
            self.client.post("/api/v1/journeys/validate/", data=p5, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
