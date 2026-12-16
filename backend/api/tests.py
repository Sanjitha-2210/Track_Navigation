"""Automated tests for RouteWise AI Module 01 API endpoints."""
from django.test import SimpleTestCase
from rest_framework import status
from rest_framework.test import APIClient


class HealthCheckEndpointTests(SimpleTestCase):
    """Verify /api/v1/health/ contract, status codes, and error structure."""

    def setUp(self) -> None:
        self.client = APIClient()

    def test_health_check_returns_expected_payload(self) -> None:
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.json(),
            {
                "status": "healthy",
                "service": "RouteWise AI API",
                "version": "1.0.0",
            },
        )

    def test_health_check_disallows_post(self) -> None:
        response = self.client.post("/api/v1/health/", data={}, format="json")
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        payload = response.json()
        self.assertIn("error", payload)
        self.assertEqual(payload["error"]["status"], status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_unknown_endpoint_returns_structured_404(self) -> None:
        response = self.client.get("/api/v1/does-not-exist/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        payload = response.json()
        self.assertIn("error", payload)
        self.assertEqual(payload["error"]["code"], "not_found")
        self.assertEqual(payload["error"]["status"], status.HTTP_404_NOT_FOUND)
