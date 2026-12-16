"""Geoapify Geocoding Autocomplete API integration service."""
import math
from typing import Any

import requests
from django.conf import settings
from rest_framework import status


class LocationServiceError(Exception):
    """Base error raised when location search fails safely."""

    def __init__(self, code: str, message: str, http_status: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class MissingCredentialsError(LocationServiceError):
    """Raised when GEOAPIFY_API_KEY is not configured on the server."""

    def __init__(self) -> None:
        super().__init__(
            code="geoapify_api_key_missing",
            message=(
                "Location search is unavailable because GEOAPIFY_API_KEY is not "
                "configured on the server."
            ),
            http_status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class ProviderTimeoutError(LocationServiceError):
    """Raised when Geoapify API times out."""

    def __init__(self) -> None:
        super().__init__(
            code="provider_timeout",
            message="Location provider request timed out. Please try again.",
            http_status=status.HTTP_504_GATEWAY_TIMEOUT,
        )


class ProviderRateLimitError(LocationServiceError):
    """Raised when Geoapify API rate-limits requests."""

    def __init__(self) -> None:
        super().__init__(
            code="provider_rate_limited",
            message="Location provider rate limit reached. Please wait and retry.",
            http_status=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class ProviderAuthError(LocationServiceError):
    """Raised when Geoapify API rejects credentials."""

    def __init__(self) -> None:
        super().__init__(
            code="provider_auth_error",
            message="Location provider authentication failed. Check server GEOAPIFY_API_KEY.",
            http_status=status.HTTP_502_BAD_GATEWAY,
        )


class ProviderResponseError(LocationServiceError):
    """Raised when Geoapify API returns an unexpected or malformed response."""

    def __init__(self, message: str = "Unable to retrieve locations from provider.") -> None:
        super().__init__(
            code="provider_error",
            message=message,
            http_status=status.HTTP_502_BAD_GATEWAY,
        )


def _is_valid_coordinate(lat: Any, lng: Any) -> bool:
    if isinstance(lat, bool) or isinstance(lng, bool):
        return False
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError):
        return False
    return (
        math.isfinite(lat_f)
        and math.isfinite(lng_f)
        and -90.0 <= lat_f <= 90.0
        and -180.0 <= lng_f <= 180.0
    )


def normalize_geoapify_result(item: Any) -> dict[str, Any] | None:
    """Normalize a single Geoapify JSON result into RouteWise AI location shape."""
    if not isinstance(item, dict):
        return None

    lat = item.get("lat")
    lng = item.get("lon")
    if not _is_valid_coordinate(lat, lng):
        return None

    city = str(item.get("city") or "").strip()
    state = str(item.get("state") or item.get("state_code") or "").strip()
    country = str(item.get("country") or item.get("country_code") or "").strip()
    formatted = str(item.get("formatted") or "").strip()
    title = str(
        item.get("name")
        or item.get("address_line1")
        or city
        or formatted
        or "Selected Location"
    ).strip()

    raw_id = str(item.get("place_id") or "").strip()
    provider_id = raw_id or f"geoapify:{float(lat):.5f},{float(lng):.5f}"

    return {
        "id": provider_id,
        "title": title,
        "address": formatted or title,
        "city": city,
        "state": state,
        "country": country,
        "latitude": round(float(lat), 6),
        "longitude": round(float(lng), 6),
    }


def search_locations(query: str, limit: int = 6) -> list[dict[str, Any]]:
    """Query Geoapify Autocomplete API and return normalized location items."""
    api_key = getattr(settings, "GEOAPIFY_API_KEY", "").strip()
    if not api_key:
        raise MissingCredentialsError()

    base_url = getattr(
        settings, "GEOAPIFY_BASE_URL", "https://api.geoapify.com/v1"
    ).rstrip("/")
    timeout_seconds = float(getattr(settings, "GEOAPIFY_TIMEOUT_SECONDS", 6.0))
    endpoint = f"{base_url}/geocode/autocomplete"

    try:
        response = requests.get(
            endpoint,
            params={
                "text": query,
                "limit": limit,
                "format": "json",
                "apiKey": api_key,
            },
            headers={"Accept": "application/json"},
            timeout=timeout_seconds,
        )
    except requests.Timeout as exc:
        raise ProviderTimeoutError() from exc
    except requests.RequestException as exc:
        raise ProviderResponseError() from exc

    if response.status_code in (401, 403):
        raise ProviderAuthError()
    if response.status_code == 429:
        raise ProviderRateLimitError()
    if response.status_code >= 400:
        raise ProviderResponseError(
            f"Location provider returned status {response.status_code}."
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise ProviderResponseError("Location provider returned invalid JSON.") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise ProviderResponseError("Location provider returned an unexpected structure.")

    normalized: list[dict[str, Any]] = []
    for raw_item in payload["results"]:
        parsed = normalize_geoapify_result(raw_item)
        if parsed is not None:
            normalized.append(parsed)

    return normalized
