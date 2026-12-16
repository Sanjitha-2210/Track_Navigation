"""Automated tests for /api/v1/locations/search/ with mocked Geoapify responses."""
from unittest.mock import MagicMock, patch

import requests
from django.test import SimpleTestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient


SAMPLE_GEOAPIFY_RESPONSE = {
    "results": [
        {
            "place_id": "51d7e8a9c4b1",
            "name": "Coimbatore",
            "formatted": "Coimbatore, TN, India",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "country": "India",
            "lat": 11.001812,
            "lon": 76.962843,
        }
    ]
}


class LocationSearchEndpointTests(SimpleTestCase):
    """Test location search validation, normalization, and provider error handling."""

    def setUp(self) -> None:
        self.client = APIClient()

    @override_settings(GEOAPIFY_API_KEY="test-geoapify-key")
    @patch("locations.services.requests.get")
    def test_valid_search_returns_normalized_locations(
        self, mock_get: MagicMock
    ) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = SAMPLE_GEOAPIFY_RESPONSE
        mock_get.return_value = mock_response

        response = self.client.get("/api/v1/locations/search/", {"q": "Coimbatore"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        payload = response.json()
        self.assertTrue(payload["success"])
        self.assertEqual(len(payload["results"]), 1)
        self.assertEqual(
            payload["results"][0],
            {
                "id": "51d7e8a9c4b1",
                "title": "Coimbatore",
                "address": "Coimbatore, TN, India",
                "city": "Coimbatore",
                "state": "Tamil Nadu",
                "country": "India",
                "latitude": 11.001812,
                "longitude": 76.962843,
            },
        )
        mock_get.assert_called_once()
        _, kwargs = mock_get.call_args
        self.assertEqual(kwargs["params"]["apiKey"], "test-geoapify-key")
        self.assertEqual(kwargs["params"]["text"], "Coimbatore")

    def test_empty_or_missing_query_returns_400(self) -> None:
        for params in ({}, {"q": ""}, {"q": "   "}):
            response = self.client.get("/api/v1/locations/search/", params)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertFalse(response.json()["success"])

    def test_query_length_bounds_return_400(self) -> None:
        short_resp = self.client.get("/api/v1/locations/search/", {"q": "a"})
        self.assertEqual(short_resp.status_code, status.HTTP_400_BAD_REQUEST)

        long_resp = self.client.get("/api/v1/locations/search/", {"q": "x" * 201})
        self.assertEqual(long_resp.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(GEOAPIFY_API_KEY="")
    def test_missing_geoapify_api_key_returns_503(self) -> None:
        response = self.client.get("/api/v1/locations/search/", {"q": "Coimbatore"})
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        payload = response.json()
        self.assertFalse(payload["success"])
        self.assertEqual(payload["error"]["code"], "geoapify_api_key_missing")

    @override_settings(GEOAPIFY_API_KEY="test-geoapify-key")
    @patch("locations.services.requests.get", side_effect=requests.Timeout("timed out"))
    def test_provider_timeout_returns_504(self, _mock_get: MagicMock) -> None:
        response = self.client.get("/api/v1/locations/search/", {"q": "Chennai"})
        self.assertEqual(response.status_code, status.HTTP_504_GATEWAY_TIMEOUT)
        self.assertEqual(response.json()["error"]["code"], "provider_timeout")

    @override_settings(GEOAPIFY_API_KEY="invalid-key")
    @patch("locations.services.requests.get")
    def test_invalid_api_key_returns_502(self, mock_get: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_get.return_value = mock_response

        response = self.client.get("/api/v1/locations/search/", {"q": "Chennai"})
        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(response.json()["error"]["code"], "provider_auth_error")

    @override_settings(GEOAPIFY_API_KEY="test-geoapify-key")
    @patch("locations.services.requests.get")
    def test_provider_rate_limit_returns_429(self, mock_get: MagicMock) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_get.return_value = mock_response

        response = self.client.get("/api/v1/locations/search/", {"q": "Madurai"})
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(response.json()["error"]["code"], "provider_rate_limited")

    @override_settings(GEOAPIFY_API_KEY="test-geoapify-key")
    @patch("locations.services.requests.get")
    def test_empty_provider_results_returns_empty_list(
        self, mock_get: MagicMock
    ) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"results": []}
        mock_get.return_value = mock_response

        response = self.client.get("/api/v1/locations/search/", {"q": "NowhereXYZ"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {"success": True, "results": []})

    @override_settings(GEOAPIFY_API_KEY="test-geoapify-key")
    @patch("locations.services.requests.get")
    def test_malformed_provider_response_returns_502(
        self, mock_get: MagicMock
    ) -> None:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"unexpected": "shape"}
        mock_get.return_value = mock_response

        response = self.client.get("/api/v1/locations/search/", {"q": "Salem"})
        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(response.json()["error"]["code"], "provider_error")
