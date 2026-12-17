"""OSRM routing provider integration service (standard driving fallback)."""
import hashlib
import logging
import math
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache
from rest_framework import status

from api.http_client import HttpClientError, RetryConfig, resilient_request

logger = logging.getLogger("routes.osrm")


class OsrmServiceError(Exception):
    """Base error raised when OSRM routing fails safely."""

    def __init__(self, code: str, message: str, http_status: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class OsrmTimeoutError(OsrmServiceError):
    """Raised when OSRM routing request times out."""

    def __init__(self) -> None:
        super().__init__(
            code="osrm_timeout",
            message="Routing service timed out. Please retry.",
            http_status=status.HTTP_504_GATEWAY_TIMEOUT,
        )


class OsrmNoRouteError(OsrmServiceError):
    """Raised when OSRM cannot find any drivable route between points."""

    def __init__(self) -> None:
        super().__init__(
            code="no_route_found",
            message="No drivable road route was found between the selected origin and destination.",
            http_status=status.HTTP_404_NOT_FOUND,
        )


class OsrmProviderError(OsrmServiceError):
    """Raised when OSRM returns an HTTP error, invalid JSON, or malformed geometry."""

    def __init__(
        self, message: str = "Routing service is currently unavailable. Please retry."
    ) -> None:
        super().__init__(
            code="osrm_provider_error",
            message=message,
            http_status=status.HTTP_502_BAD_GATEWAY,
        )


def _validate_coord(lat: float, lng: float) -> None:
    if (
        not math.isfinite(lat)
        or not math.isfinite(lng)
        or not (-90.0 <= lat <= 90.0)
        or not (-180.0 <= lng <= 180.0)
    ):
        raise ValueError("Coordinates must be finite and within valid lat/lng bounds.")


def _is_valid_geojson_linestring(geometry: Any) -> bool:
    if not isinstance(geometry, dict):
        return False
    if geometry.get("type") != "LineString":
        return False
    coords = geometry.get("coordinates")
    if not isinstance(coords, list) or len(coords) < 2:
        return False
    for pt in coords[:5]:
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            return False
    return True


def fetch_osrm_routes(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    alternatives: int = 3,
) -> list[dict[str, Any]]:
    """Query OSRM Route Service and return validated raw route objects."""
    _validate_coord(origin_lat, origin_lng)
    _validate_coord(dest_lat, dest_lng)

    base_url = getattr(
        settings, "OSRM_BASE_URL", "https://router.project-osrm.org"
    ).rstrip("/")
    read_timeout = float(getattr(settings, "OSRM_TIMEOUT_SECONDS", 8.0))
    cache_ttl = int(getattr(settings, "ROUTING_CACHE_TTL_SECONDS", 1800))

    cache_sig = hashlib.sha256(
        f"{base_url}|{origin_lat:.5f},{origin_lng:.5f}|{dest_lat:.5f},{dest_lng:.5f}|{alternatives}".encode(
            "utf-8"
        )
    ).hexdigest()[:20]
    cache_key = f"routewise:osrm:{cache_sig}"

    cached = cache.get(cache_key)
    if isinstance(cached, list) and cached:
        logger.info("osrm_telemetry cache=HIT routes=%d", len(cached))
        return cached

    # OSRM expects longitude,latitude ordering
    coord_segment = f"{origin_lng},{origin_lat};{dest_lng},{dest_lat}"
    endpoint = f"{base_url}/route/v1/driving/{coord_segment}"

    try:
        response, telemetry = resilient_request(
            "GET",
            endpoint,
            params={
                "alternatives": alternatives,
                "steps": "true",
                "overview": "full",
                "geometries": "geojson",
            },
            headers={"Accept": "application/json"},
            request_fn=requests.get,
            config=RetryConfig(
                connect_timeout=3.5,
                read_timeout=read_timeout,
                max_retries=1,
                base_delay_seconds=0.4,
                total_budget_seconds=read_timeout + 3.0,
            ),
        )
    except HttpClientError as exc:
        if exc.kind == "timeout":
            raise OsrmTimeoutError() from exc
        if exc.status_code == 400:
            raise OsrmProviderError("Routing request could not be processed for these coordinates.") from exc
        raise OsrmProviderError(exc.message) from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise OsrmProviderError("Routing service returned an invalid response.") from exc

    if not isinstance(payload, dict):
        raise OsrmProviderError("Routing service returned an unexpected payload.")

    osrm_code = payload.get("code")
    if osrm_code in ("NoRoute", "NoSegment"):
        raise OsrmNoRouteError()
    if osrm_code != "Ok":
        if response.status_code == 400:
            raise OsrmProviderError("Routing request could not be processed for these coordinates.")
        raise OsrmProviderError()

    raw_routes = payload.get("routes")
    if not isinstance(raw_routes, list) or len(raw_routes) == 0:
        raise OsrmNoRouteError()

    valid_routes: list[dict[str, Any]] = []
    for route in raw_routes[:3]:
        if not isinstance(route, dict):
            continue
        if not _is_valid_geojson_linestring(route.get("geometry")):
            raise OsrmProviderError("Routing service returned invalid route geometry.")
        distance = route.get("distance")
        duration = route.get("duration")
        if not isinstance(distance, (int, float)) or not isinstance(duration, (int, float)):
            raise OsrmProviderError("Routing service returned invalid route metrics.")
        valid_routes.append(
            {
                **route,
                "provider": "osrm",
                "routing_mode": "standard_driving",
            }
        )

    if not valid_routes:
        raise OsrmNoRouteError()

    cache.set(cache_key, valid_routes, timeout=cache_ttl)
    logger.info(
        "osrm_telemetry cache=MISS routes=%d attempts=%d elapsed_ms=%s",
        len(valid_routes),
        telemetry.get("attempts", 1),
        telemetry.get("elapsed_ms", 0),
    )
    return valid_routes
