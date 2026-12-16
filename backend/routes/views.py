"""API views for Module 03 multi-route generation and selection."""
from django.core.cache import cache
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from routes.serializers import (
    RouteGenerateRequestSerializer,
    RouteSelectRequestSerializer,
)
from routes.services.osrm_service import OsrmServiceError, fetch_osrm_routes
from routes.services.route_comparison_service import compare_routes
from routes.services.route_service import process_osrm_routes

ROUTE_CACHE_TTL_SECONDS = 3600
TRUCK_ROUTING_NOTICE = (
    "Routes are based on standard road-routing data. "
    "Truck-specific road restrictions have not yet been verified."
)


def _cache_key(journey_id: str) -> str:
    return f"routewise:journey:{journey_id}"


@api_view(["POST"])
def generate_routes(request: Request) -> Response:
    """Generate up to three real alternative routes from OSRM for a journey."""
    serializer = RouteGenerateRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": "Invalid journey data for route generation.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "fields": serializer.errors,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    journey_id = data["journey_id"]
    origin = data["origin"]
    destination = data["destination"]

    try:
        raw_routes = fetch_osrm_routes(
            origin_lat=float(origin["latitude"]),
            origin_lng=float(origin["longitude"]),
            dest_lat=float(destination["latitude"]),
            dest_lng=float(destination["longitude"]),
            alternatives=3,
        )
    except OsrmServiceError as exc:
        return Response(
            {
                "success": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "status": exc.http_status,
                },
            },
            status=exc.http_status,
        )

    processed_routes = process_osrm_routes(
        raw_routes=raw_routes,
        departure_dt=data["departure_datetime"],
        departure_timezone=data["departure_timezone"],
        journey_id=journey_id,
    )
    compared = compare_routes(processed_routes)
    routes = compared["routes"]

    journey_snapshot = {
        "journey_id": journey_id,
        "origin": origin,
        "destination": destination,
        "departure_datetime": data["departure_datetime"].isoformat(),
        "departure_timezone": data["departure_timezone"],
        "load_weight_lb": data["load_weight_lb"],
    }

    cache.set(
        _cache_key(journey_id),
        {
            "journey": journey_snapshot,
            "routes_by_id": {r["route_id"]: r for r in routes},
            "selected_route_id": None,
        },
        timeout=ROUTE_CACHE_TTL_SECONDS,
    )

    alternatives_notice = None
    if len(routes) < 3:
        alternatives_notice = (
            f"OSRM returned {len(routes)} drivable route"
            f"{'s' if len(routes) != 1 else ''} for this corridor "
            "(fewer than 3 alternatives were available)."
        )

    return Response(
        {
            "success": True,
            "journey_id": journey_id,
            "routes": routes,
            "comparison": compared["comparison"],
            "alternatives_count": len(routes),
            "alternatives_notice": alternatives_notice,
            "truck_notice": TRUCK_ROUTING_NOTICE,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
def select_route(request: Request) -> Response:
    """Validate and record the driver's selected route for Module 04."""
    serializer = RouteSelectRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": "Invalid route selection payload.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "fields": serializer.errors,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    journey_id = serializer.validated_data["journey_id"].strip()
    route_id = serializer.validated_data["route_id"].strip()

    cached = cache.get(_cache_key(journey_id))
    if not isinstance(cached, dict):
        return Response(
            {
                "success": False,
                "error": {
                    "code": "journey_routes_not_found",
                    "message": "No generated routes found for this journey. Please generate routes again.",
                    "status": status.HTTP_404_NOT_FOUND,
                },
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    routes_by_id = cached.get("routes_by_id") or {}
    selected_route = routes_by_id.get(route_id)
    if selected_route is None:
        return Response(
            {
                "success": False,
                "error": {
                    "code": "invalid_route_selection",
                    "message": "The selected route does not belong to this journey.",
                    "status": status.HTTP_400_BAD_REQUEST,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    cached["selected_route_id"] = route_id
    cache.set(_cache_key(journey_id), cached, timeout=ROUTE_CACHE_TTL_SECONDS)

    return Response(
        {
            "success": True,
            "message": f"{selected_route['route_name']} selected and preserved for weather analysis.",
            "journey_id": journey_id,
            "journey": cached["journey"],
            "selected_route": selected_route,
            "next_step": "weather_analysis",
        },
        status=status.HTTP_200_OK,
    )
