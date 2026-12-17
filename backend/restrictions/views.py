"""API views for Module 05 truck road restriction intelligence."""
import hashlib
import json
import logging

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from journeys.persistence import ensure_journey_record, upsert_route_records
from journeys.truck_profile import normalize_truck_profile
from restrictions.models import RestrictionFinding
from restrictions.serializers import RestrictionAnalyzeRequestSerializer
from restrictions.services.osm_restriction_provider import (
    OSM_ATTRIBUTION,
    RestrictionServiceError,
    fetch_restrictions_for_routes,
)
from restrictions.services.restriction_evaluator_service import evaluate_route_restrictions

logger = logging.getLogger("restrictions.views")


def _restrictions_cache_key(journey_id: str, profile: dict) -> str:
    digest = hashlib.sha256(
        json.dumps(profile, sort_keys=True).encode("utf-8")
    ).hexdigest()[:12]
    return f"routewise:restrictions:{journey_id}:{digest}"


@api_view(["POST"])
def analyze_route_restrictions(request: Request) -> Response:
    """Evaluate all candidate routes against truck profile using OSM Overpass data."""
    serializer = RestrictionAnalyzeRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": "Invalid restriction analysis request.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "fields": serializer.errors,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    journey_id = data["journey_id"].strip()

    cached_journey = cache.get(f"routewise:journey:{journey_id}")
    if isinstance(cached_journey, dict):
        journey = cached_journey.get("journey") or data.get("journey") or {}
        routes = list((cached_journey.get("routes_by_id") or {}).values()) or data.get("routes")
    else:
        journey = data.get("journey") or {}
        routes = data.get("routes")

    if not routes:
        return Response(
            {
                "success": False,
                "error": {
                    "code": "journey_routes_not_found",
                    "message": "No generated routes found for this journey. Please generate routes first.",
                    "status": status.HTTP_404_NOT_FOUND,
                },
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    raw_tp = data.get("truck_profile") or journey.get("truck_profile")
    fallback_lb = journey.get("load_weight_lb")
    normalized_tp = normalize_truck_profile(raw_tp, fallback_load_weight_lb=fallback_lb)

    cache_key = _restrictions_cache_key(journey_id, normalized_tp)
    cached_result = cache.get(cache_key)
    if isinstance(cached_result, dict) and cached_result.get("success") is True:
        logger.info("route_restrictions_cache_hit journey_id=%s", journey_id)
        return Response(cached_result, status=status.HTTP_200_OK)

    try:
        raw_elements = fetch_restrictions_for_routes(routes)
    except RestrictionServiceError as exc:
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

    evaluated_routes = [
        evaluate_route_restrictions(
            route=route,
            truck_profile=normalized_tp,
            raw_elements=raw_elements,
            provider_available=True,
        )
        for route in routes
    ]

    if journey and all("estimated_arrival_datetime" in r for r in routes):
        with transaction.atomic():
            db_journey = ensure_journey_record(journey_id, {**journey, "truck_profile": normalized_tp})
            db_routes = {r.route_id: r for r in upsert_route_records(db_journey, routes)}
            for rest in evaluated_routes:
                route_obj = db_routes.get(rest["route_id"])
                if route_obj is None:
                    continue
                for finding in rest.get("findings") or []:
                    RestrictionFinding.objects.update_or_create(
                        route=route_obj,
                        source_id=str(finding.get("source_id") or "unknown"),
                        restriction_type=str(finding.get("restriction_type") or "UNKNOWN"),
                        defaults={
                            "journey": db_journey,
                            "source": str(finding.get("source") or "osm_overpass"),
                            "attribution": str(finding.get("attribution") or ""),
                            "status": str(finding.get("status") or "UNKNOWN"),
                            "severity": str(finding.get("severity") or "UNKNOWN"),
                            "road_name": str(finding.get("road_name") or ""),
                            "latitude": finding.get("latitude"),
                            "longitude": finding.get("longitude"),
                            "distance_from_route_m": finding.get("distance_from_route_m"),
                            "truck_value": finding.get("truck_value"),
                            "limit_value": finding.get("limit_value"),
                            "unit": str(finding.get("unit") or ""),
                            "message": str(finding.get("message") or ""),
                            "raw_tags": finding.get("raw_tags") or {},
                        },
                    )

    payload = {
        "success": True,
        "journey_id": journey_id,
        "attribution": OSM_ATTRIBUTION,
        "truck_profile": normalized_tp,
        "routes": evaluated_routes,
    }
    ttl = int(getattr(settings, "OVERPASS_CACHE_TTL_SECONDS", 1800))
    cache.set(cache_key, payload, timeout=ttl)
    return Response(payload, status=status.HTTP_200_OK)
