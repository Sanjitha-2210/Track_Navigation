"""Automated tests for /api/v1/journeys/validate/."""
from datetime import datetime, timedelta, timezone
import uuid

from django.test import SimpleTestCase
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


class JourneyValidationEndpointTests(SimpleTestCase):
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
