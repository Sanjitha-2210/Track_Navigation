"""Valhalla truck-aware routing provider integration service."""
import hashlib
import logging
import math
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache
from rest_framework import status

from api.http_client import HttpClientError, RetryConfig, resilient_request

logger = logging.getLogger("routes.valhalla")


class ValhallaServiceError(Exception):
    """Base error raised when Valhalla truck routing fails."""

    def __init__(self, code: str, message: str, http_status: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class ValhallaTimeoutError(ValhallaServiceError):
    def __init__(self) -> None:
        super().__init__(
            code="valhalla_timeout",
            message="Truck routing engine timed out. Please retry.",
            http_status=status.HTTP_504_GATEWAY_TIMEOUT,
        )


class ValhallaNoRouteError(ValhallaServiceError):
    def __init__(
        self,
        message: str = "No truck-compatible road route was found between the selected origin and destination.",
    ) -> None:
        super().__init__(
            code="no_truck_route_found",
            message=message,
            http_status=status.HTTP_404_NOT_FOUND,
        )


class ValhallaProviderError(ValhallaServiceError):
    def __init__(
        self, message: str = "Truck routing engine is currently unavailable."
    ) -> None:
        super().__init__(
            code="valhalla_provider_error",
            message=message,
            http_status=status.HTTP_502_BAD_GATEWAY,
        )


def decode_polyline6(encoded: str) -> list[list[float]]:
    """Decode Valhalla precision-6 encoded polyline into GeoJSON [lng, lat] coordinates."""
    if not isinstance(encoded, str) or not encoded:
        return []

    coordinates: list[list[float]] = []
    index = 0
    lat = 0
    lng = 0
    length = len(encoded)

    while index < length:
        for coord_idx in range(2):
            shift = 0
            result = 0
            while index < length:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if (result & 1) else (result >> 1)
            if coord_idx == 0:
                lat += delta
            else:
                lng += delta
        coordinates.append([round(lng / 1e6, 6), round(lat / 1e6, 6)])

    return coordinates


def _validate_coord(lat: float, lng: float) -> None:
    if (
        not math.isfinite(lat)
        or not math.isfinite(lng)
        or not (-90.0 <= lat <= 90.0)
        or not (-180.0 <= lng <= 180.0)
    ):
        raise ValueError("Coordinates must be finite and within valid lat/lng bounds.")


def build_valhalla_truck_options(
    truck_profile: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build Valhalla costing_options.truck from normalized truck_profile."""
    if not isinstance(truck_profile, dict):
        return {}

    opts: dict[str, Any] = {}
    height_m = truck_profile.get("height_m")
    width_m = truck_profile.get("width_m")
    length_m = truck_profile.get("length_m")
    gvw_kg = truck_profile.get("effective_gvw_kg")
    axle_load_kg = truck_profile.get("max_axle_load_kg")
    axle_count = truck_profile.get("axle_count")

    if isinstance(height_m, (int, float)) and height_m > 0:
        opts["height"] = round(float(height_m), 2)
    if isinstance(width_m, (int, float)) and width_m > 0:
        opts["width"] = round(float(width_m), 2)
    if isinstance(length_m, (int, float)) and length_m > 0:
        opts["length"] = round(float(length_m), 2)
    if isinstance(gvw_kg, (int, float)) and gvw_kg > 0:
        # Valhalla truck.weight is in metric tons
        opts["weight"] = round(float(gvw_kg) / 1000.0, 2)
    if isinstance(axle_load_kg, (int, float)) and axle_load_kg > 0:
        opts["axle_load"] = round(float(axle_load_kg) / 1000.0, 2)
    if isinstance(axle_count, int) and axle_count >= 2:
        opts["axle_count"] = axle_count

    return opts


def _normalize_valhalla_trip(trip: dict[str, Any]) -> dict[str, Any]:
    """Convert a single Valhalla trip object into our normalized raw route structure."""
    legs = trip.get("legs")
    if not isinstance(legs, list) or not legs:
        raise ValhallaProviderError("Truck routing engine returned a trip without legs.")

    all_coords: list[list[float]] = []
    normalized_legs: list[dict[str, Any]] = []
    total_distance_m = 0.0
    total_duration_s = 0.0

    for leg in legs:
        if not isinstance(leg, dict):
            continue
        shape = leg.get("shape")
        coords = decode_polyline6(shape) if isinstance(shape, str) else []
        if coords:
            if all_coords and all_coords[-1] == coords[0]:
                all_coords.extend(coords[1:])
            else:
                all_coords.extend(coords)

        leg_summary = leg.get("summary") or {}
        leg_dist_m = float(leg_summary.get("length") or 0.0) * 1000.0
        leg_dur_s = float(leg_summary.get("time") or 0.0)
        total_distance_m += leg_dist_m
        total_duration_s += leg_dur_s

        maneuvers = leg.get("maneuvers") or []
        steps: list[dict[str, Any]] = []
        street_names_seen: list[str] = []
        for m in maneuvers:
            if not isinstance(m, dict):
                continue
            streets = m.get("street_names") or []
            road_name = str(streets[0]).strip() if streets else ""
            if road_name and road_name not in street_names_seen and len(street_names_seen) < 3:
                street_names_seen.append(road_name)
            steps.append(
                {
                    "name": road_name or str(m.get("instruction") or "").strip(),
                    "maneuver": {
                        "type": str(m.get("type") or ""),
                        "modifier": "",
                    },
                    "distance": round(float(m.get("length") or 0.0) * 1000.0, 1),
                    "duration": round(float(m.get("time") or 0.0), 1),
                }
            )

        normalized_legs.append(
            {
                "summary": " / ".join(street_names_seen),
                "steps": steps,
            }
        )

    trip_summary = trip.get("summary") or {}
    if isinstance(trip_summary.get("length"), (int, float)):
        total_distance_m = float(trip_summary["length"]) * 1000.0
    if isinstance(trip_summary.get("time"), (int, float)):
        total_duration_s = float(trip_summary["time"])

    if len(all_coords) < 2:
        raise ValhallaProviderError("Truck routing engine returned invalid route geometry.")

    return {
        "provider": "valhalla",
        "routing_mode": "truck",
        "distance": round(total_distance_m, 1),
        "duration": round(total_duration_s, 1),
        "geometry": {
            "type": "LineString",
            "coordinates": all_coords,
        },
        "legs": normalized_legs,
    }


def fetch_valhalla_routes(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    truck_profile: dict[str, Any] | None = None,
    alternatives: int = 2,
) -> list[dict[str, Any]]:
    """Query Valhalla /route with costing='truck' and return normalized route objects."""
    _validate_coord(origin_lat, origin_lng)
    _validate_coord(dest_lat, dest_lng)

    base_url = getattr(
        settings, "VALHALLA_BASE_URL", "https://valhalla1.openstreetmap.de"
    ).strip().rstrip("/")
    if not base_url:
        raise ValhallaProviderError("VALHALLA_BASE_URL is not configured.")

    read_timeout = float(getattr(settings, "VALHALLA_TIMEOUT_SECONDS", 15.0))
    cache_ttl = int(getattr(settings, "ROUTING_CACHE_TTL_SECONDS", 1800))

    truck_opts = build_valhalla_truck_options(truck_profile)
    payload: dict[str, Any] = {
        "locations": [
            {"lat": round(origin_lat, 6), "lon": round(origin_lng, 6)},
            {"lat": round(dest_lat, 6), "lon": round(dest_lng, 6)},
        ],
        "costing": "truck",
        "alternates": max(0, min(2, int(alternatives))),
        "directions_options": {"units": "kilometers"},
    }
    if truck_opts:
        payload["costing_options"] = {"truck": truck_opts}

    cache_sig = hashlib.sha256(
        f"{base_url}|{origin_lat:.5f},{origin_lng:.5f}|{dest_lat:.5f},{dest_lng:.5f}|{sorted(truck_opts.items())}|{alternatives}".encode(
            "utf-8"
        )
    ).hexdigest()[:20]
    cache_key = f"routewise:valhalla:{cache_sig}"

    cached = cache.get(cache_key)
    if isinstance(cached, list) and cached:
        logger.info("valhalla_telemetry cache=HIT routes=%d", len(cached))
        return cached

    endpoint = f"{base_url}/route"
    try:
        response, telemetry = resilient_request(
            "POST",
            endpoint,
            json_body=payload,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            request_fn=requests.post,
            config=RetryConfig(
                connect_timeout=4.0,
                read_timeout=read_timeout,
                max_retries=1,
                base_delay_seconds=0.4,
                total_budget_seconds=read_timeout + 3.0,
            ),
        )
    except HttpClientError as exc:
        if exc.kind == "timeout":
            raise ValhallaTimeoutError() from exc
        if exc.status_code == 400:
            raise ValhallaNoRouteError(
                "No truck-compatible road route could be found for these coordinates and vehicle dimensions."
            ) from exc
        raise ValhallaProviderError(exc.message) from exc

    try:
        data = response.json()
    except ValueError as exc:
        raise ValhallaProviderError("Truck routing engine returned invalid JSON.") from exc

    if not isinstance(data, dict) or not isinstance(data.get("trip"), dict):
        err_msg = str(data.get("error") or "") if isinstance(data, dict) else ""
        if "no path" in err_msg.lower():
            raise ValhallaNoRouteError()
        raise ValhallaProviderError("Truck routing engine returned an unexpected payload.")

    trips: list[dict[str, Any]] = [data["trip"]]
    for alt in data.get("alternates") or []:
        if isinstance(alt, dict) and isinstance(alt.get("trip"), dict):
            trips.append(alt["trip"])

    normalized_routes = [_normalize_valhalla_trip(t) for t in trips[:3]]
    cache.set(cache_key, normalized_routes, timeout=cache_ttl)
    logger.info(
        "valhalla_telemetry cache=MISS routes=%d attempts=%d elapsed_ms=%s truck_opts=%s",
        len(normalized_routes),
        telemetry.get("attempts", 1),
        telemetry.get("elapsed_ms", 0),
        truck_opts,
    )
    return normalized_routes
