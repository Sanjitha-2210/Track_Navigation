"""API views for Module 03 multi-route generation, truck-aware routing, and selection."""
import logging

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from api.middleware import PipelineTimer, get_request_id
from journeys.models import Journey
from journeys.persistence import (
    ensure_journey_record,
    resolve_journey_uuid,
    upsert_route_records,
)
from journeys.truck_profile import normalize_truck_profile
from journeys.views import _serialize_journey_model
from restrictions.models import RestrictionFinding
from restrictions.services.osm_restriction_provider import (
    RestrictionServiceError,
    fetch_restrictions_for_routes,
)
from restrictions.services.road_hazard_service import RoadHazardService
from restrictions.services.truck_compatibility_service import TruckCompatibilityService
from routes.models import Route

from routes.serializers import (
    RouteGenerateRequestSerializer,
    RouteSelectRequestSerializer,
)
from routes.services.osrm_service import OsrmServiceError, fetch_osrm_routes
from routes.services.route_comparison_service import compare_routes
from routes.services.route_service import process_osrm_routes
from routes.services.valhalla_service import (
    ValhallaNoRouteError,
    ValhallaServiceError,
    fetch_valhalla_routes,
)

logger = logging.getLogger("routes.views")

ROUTE_CACHE_TTL_SECONDS = 3600
TRUCK_ROUTING_NOTICE = (
    "Routes are based on standard road-routing data. "
    "Truck-specific road restrictions have not yet been verified."
)


def _cache_key(journey_id: str) -> str:
    return f"routewise:journey:{journey_id}"


@api_view(["POST"])
def generate_routes(request: Request) -> Response:
    """Generate up to three truck-aware (Valhalla) or fallback (OSRM) routes for a journey."""
    request_id = get_request_id(request)
    timer = PipelineTimer(request_id)

    with timer.stage("validation"):
        serializer = RouteGenerateRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "success": False,
                    "request_id": request_id,
                    "status": "invalid_request",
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
    raw_tp = data.get("truck_profile")
    normalized_tp = normalize_truck_profile(
        raw_tp, fallback_load_weight_lb=float(data["load_weight_lb"])
    )

    configured_provider = getattr(settings, "ROUTING_PROVIDER", "valhalla").strip().lower()
    routing_provider = configured_provider
    routing_mode = "truck" if configured_provider == "valhalla" else "standard_driving"
    warnings: list[str] = []
    raw_routes: list[dict] = []

    with timer.stage("routing"):
        if configured_provider == "valhalla":
            try:
                raw_routes = fetch_valhalla_routes(
                    origin_lat=float(origin["latitude"]),
                    origin_lng=float(origin["longitude"]),
                    dest_lat=float(destination["latitude"]),
                    dest_lng=float(destination["longitude"]),
                    truck_profile=normalized_tp,
                    alternatives=2,
                )
                routing_provider = "valhalla"
                routing_mode = "truck"
            except ValhallaNoRouteError as exc:
                logger.warning(
                    "route_generation_no_truck_route request_id=%s journey_id=%s reason=%s",
                    request_id,
                    journey_id,
                    exc.message,
                )
                return Response(
                    {
                        "success": False,
                        "request_id": request_id,
                        "status": "no_route_found",
                        "error": {
                            "code": exc.code,
                            "message": exc.message,
                            "status": exc.http_status,
                        },
                    },
                    status=exc.http_status,
                )
            except ValhallaServiceError as exc:
                logger.warning(
                    "valhalla_fallback_to_osrm request_id=%s journey_id=%s code=%s reason=%s",
                    request_id,
                    journey_id,
                    exc.code,
                    exc.message,
                )
                warnings.append(
                    "Truck-aware routing (Valhalla) was unavailable; routes were generated using OSRM standard driving fallback and are not truck-certified."
                )
                try:
                    raw_routes = fetch_osrm_routes(
                        origin_lat=float(origin["latitude"]),
                        origin_lng=float(origin["longitude"]),
                        dest_lat=float(destination["latitude"]),
                        dest_lng=float(destination["longitude"]),
                        alternatives=3,
                    )
                    routing_provider = "osrm"
                    routing_mode = "standard_driving"
                except OsrmServiceError as osrm_exc:
                    return Response(
                        {
                            "success": False,
                            "request_id": request_id,
                            "status": "provider_unavailable" if osrm_exc.http_status >= 500 else "no_route_found",
                            "error": {
                                "code": osrm_exc.code,
                                "message": osrm_exc.message,
                                "status": osrm_exc.http_status,
                            },
                        },
                        status=osrm_exc.http_status,
                    )
        else:
            try:
                raw_routes = fetch_osrm_routes(
                    origin_lat=float(origin["latitude"]),
                    origin_lng=float(origin["longitude"]),
                    dest_lat=float(destination["latitude"]),
                    dest_lng=float(destination["longitude"]),
                    alternatives=3,
                )
                routing_provider = "osrm"
                routing_mode = "standard_driving"
            except OsrmServiceError as exc:
                return Response(
                    {
                        "success": False,
                        "request_id": request_id,
                        "status": "timeout" if exc.code == "osrm_timeout" else "provider_unavailable",
                        "error": {
                            "code": exc.code,
                            "message": exc.message,
                            "status": exc.http_status,
                        },
                    },
                    status=exc.http_status,
                )

    with timer.stage("normalization"):
        processed_routes = process_osrm_routes(
            raw_routes=raw_routes,
            departure_dt=data["departure_datetime"],
            departure_timezone=data["departure_timezone"],
            journey_id=journey_id,
        )
        compared = compare_routes(processed_routes)
        routes = compared["routes"]

    truck_notice = TRUCK_ROUTING_NOTICE
    overall_verification_status = "UNKNOWN"

    with timer.stage("restrictions"):
        if raw_tp:
            raw_elements: list[dict] = []
            provider_ok = True
            provider_err: str | None = None
            try:
                raw_elements = fetch_restrictions_for_routes(routes)
            except RestrictionServiceError as exc:
                provider_ok = False
                provider_err = exc.message
                warnings.append(
                    f"Road restriction verification unavailable ({exc.message}). Missing restrictions are treated as UNKNOWN."
                )

            has_violation = False
            has_warning = False
            has_verified = False
            for route in routes:
                rest_eval = TruckCompatibilityService.evaluate(
                    route=route,
                    truck_profile=normalized_tp,
                    raw_elements=raw_elements,
                    provider_available=provider_ok,
                    provider_error=provider_err,
                )
                hazard_eval = RoadHazardService.evaluate_route_hazards(
                    route=route,
                    raw_elements=raw_elements,
                    provider_available=provider_ok,
                    provider_error=provider_err,
                )
                route["restrictions"] = rest_eval
                route["road_hazards"] = hazard_eval
                route["restriction_verification_status"] = rest_eval.get("verification_status", "UNKNOWN")
                route["truck_compatibility"] = {
                    "status": rest_eval.get("status", "UNKNOWN"),
                    "verification_status": rest_eval.get("verification_status", "UNKNOWN"),
                    "eligible_for_truck": bool(rest_eval.get("eligible_for_truck", True)),
                    "verified_segments": rest_eval.get("verified_segments", 0),
                    "incompatible_segments": rest_eval.get("incompatible_segments", 0),
                    "unknown_segments": rest_eval.get("unknown_segments", 0),
                    "total_segments": rest_eval.get("total_segments", 0),
                    "violation_count": rest_eval.get("violation_count", 0),
                    "warning_count": rest_eval.get("warning_count", 0),
                }
                route["restriction_summary"] = {
                    "data_coverage": rest_eval.get("data_coverage", "UNKNOWN"),
                    "coverage_notice": rest_eval.get("coverage_notice", ""),
                    "retrieved_at": rest_eval.get("retrieved_at"),
                    "attribution": rest_eval.get("attribution", ""),
                }
                route["warnings"] = [
                    f.get("message")
                    for f in (rest_eval.get("findings") or [])
                    if f.get("status") in ("VIOLATION", "WARNING") and f.get("message")
                ]
                if rest_eval.get("status") == "VIOLATION":
                    has_violation = True
                elif rest_eval.get("status") == "WARNING":
                    has_warning = True
                if rest_eval.get("verification_status") == "VERIFIED_COMPATIBLE":
                    has_verified = True

            if not provider_ok:
                overall_verification_status = "DATA_UNAVAILABLE"
                if routing_mode == "truck":
                    truck_notice = (
                        "Valhalla truck-aware routing generated candidate routes; live OSM Overpass "
                        f"corridor check was unavailable ({provider_err or 'provider error'}). "
                        "Additional unmapped restrictions remain UNKNOWN."
                    )
                else:
                    truck_notice = (
                        "OSRM generated standard road routes; live OSM truck restriction data "
                        f"was unavailable ({provider_err or 'provider error'}). Restrictions marked UNKNOWN."
                    )
            elif has_violation:
                overall_verification_status = "CONFIRMED_INCOMPATIBLE"
                truck_notice = (
                    "Truck road restrictions verified against OpenStreetMap: one or more candidate "
                    "routes have confirmed vehicle violations and will be excluded from recommendation."
                )
            elif has_warning:
                overall_verification_status = "VERIFIED_COMPATIBLE" if has_verified else "UNKNOWN"
                truck_notice = (
                    "Truck-aware routing & OpenStreetMap check completed: advisory road warnings "
                    "detected on one or more candidate routes (© OpenStreetMap contributors)."
                )
            elif has_verified:
                overall_verification_status = "VERIFIED_COMPATIBLE"
                truck_notice = (
                    "Truck-aware routing & OpenStreetMap restriction check completed "
                    "(© OpenStreetMap contributors). Proceed to Weather & Risk Analysis for full scoring."
                )
            else:
                overall_verification_status = "UNKNOWN"
                if routing_mode == "truck":
                    truck_notice = (
                        "Valhalla truck-aware routing evaluated vehicle dimensions & weight; "
                        "no tagged Overpass restrictions were found along the corridor (untagged segments remain UNKNOWN)."
                    )
                else:
                    truck_notice = (
                        "Standard road-routing fallback used; no tagged Overpass restrictions were found "
                        "(untagged segments remain UNKNOWN)."
                    )
        else:
            if routing_mode == "truck":
                truck_notice = (
                    "Valhalla truck-aware routing generated candidate routes using vehicle weight; "
                    "specify full truck dimensions for bridge/width/height verification."
                )
            for route in routes:
                route["restriction_verification_status"] = "UNKNOWN"
                route["truck_compatibility"] = {
                    "status": "UNKNOWN",
                    "verification_status": "UNKNOWN",
                    "eligible_for_truck": True,
                    "violation_count": 0,
                    "warning_count": 0,
                }
                route["restriction_summary"] = {
                    "data_coverage": "UNKNOWN",
                    "coverage_notice": "Full truck dimensions not provided.",
                    "attribution": "",
                }
                route["warnings"] = []

    # Filter out confirmed incompatible routes when selecting recommended_route_id
    eligible_routes = [
        r for r in routes if (r.get("truck_compatibility") or {}).get("eligible_for_truck", True)
    ]
    if eligible_routes:
        best_route = min(eligible_routes, key=lambda r: float(r.get("preliminary_score") or 0.0))
        recommended_route_id = best_route["route_id"]
        compared["comparison"]["preliminary_recommended_route_id"] = recommended_route_id
    else:
        recommended_route_id = None
        compared["comparison"]["preliminary_recommended_route_id"] = None
        warnings.append(
            "All candidate routes have confirmed truck restriction violations; no compatible route is recommended."
        )

    for route in routes:
        tc = route.get("truck_compatibility") or {}
        if not tc.get("eligible_for_truck", True):
            route["recommendation_reasons"] = [
                "Excluded: confirmed truck dimension, weight, or HGV access violation."
            ]
        elif route["route_id"] == recommended_route_id:
            route["recommendation_reasons"] = [
                f"Best balanced eligible route ({routing_provider.upper()} {routing_mode})."
            ]
        else:
            route["recommendation_reasons"] = [
                f"Eligible alternative (+{route.get('delta_distance_km', 0)} km, +{route.get('delta_duration_minutes', 0)} min)."
            ]

    journey_snapshot = {
        "journey_id": journey_id,
        "origin": origin,
        "destination": destination,
        "departure_datetime": data["departure_datetime"].isoformat(),
        "departure_timezone": data["departure_timezone"],
        "load_weight_lb": data["load_weight_lb"],
        "truck_profile": raw_tp,
    }

    with timer.stage("persistence"):
        with transaction.atomic():
            db_journey = ensure_journey_record(journey_id, journey_snapshot)
            saved_routes = upsert_route_records(db_journey, routes)
            db_routes_by_id = {r.route_id: r for r in saved_routes}
            if raw_tp:
                for route_dict in routes:
                    db_route = db_routes_by_id.get(route_dict["route_id"])
                    rest_eval = route_dict.get("restrictions")
                    if db_route is None or not isinstance(rest_eval, dict):
                        continue
                    RestrictionFinding.objects.filter(route=db_route).delete()
                    seen_keys: set[tuple[str, str]] = set()
                    findings_to_create: list[RestrictionFinding] = []
                    for f in (rest_eval.get("findings") or []):
                        source_id = str(f.get("source_id") or "")[:120]
                        restriction_type = str(f.get("restriction_type") or "unknown")[:60]
                        uniq_key = (source_id, restriction_type)
                        if uniq_key in seen_keys:
                            continue
                        seen_keys.add(uniq_key)
                        findings_to_create.append(
                            RestrictionFinding(
                                journey=db_journey,
                                route=db_route,
                                source_id=source_id,
                                source=str(f.get("source") or "osm_overpass")[:40],
                                attribution=str(f.get("attribution") or "")[:200],
                                restriction_type=restriction_type,
                                status=str(f.get("status") or "UNKNOWN")[:20],
                                severity=str(f.get("severity") or "UNKNOWN")[:20],
                                road_name=str(f.get("road_name") or "")[:255],
                                latitude=f.get("latitude"),
                                longitude=f.get("longitude"),
                                distance_from_route_m=f.get("distance_from_route_m"),
                                truck_value=f.get("truck_value"),
                                limit_value=f.get("limit_value"),
                                unit=str(f.get("unit") or "")[:20],
                                message=str(f.get("message") or ""),
                                raw_tags=f.get("raw_tags") if isinstance(f.get("raw_tags"), dict) else {},
                            )
                        )
                    if findings_to_create:
                        RestrictionFinding.objects.bulk_create(findings_to_create)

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
        provider_label = "Valhalla truck router" if routing_provider == "valhalla" else "OSRM"
        alternatives_notice = (
            f"{provider_label} returned {len(routes)} drivable route"
            f"{'s' if len(routes) != 1 else ''} for this corridor "
            "(fewer than 3 alternatives were available)."
        )

    response_status = (
        "no_compatible_route"
        if recommended_route_id is None
        else ("partial_success" if warnings or overall_verification_status == "DATA_UNAVAILABLE" else "success")
    )

    return Response(
        {
            "success": True,
            "request_id": request_id,
            "status": response_status,
            "journey_id": journey_id,
            "origin": origin,
            "destination": destination,
            "truck_profile": normalized_tp,
            "routing_provider": routing_provider,
            "routing_mode": routing_mode,
            "recommended_route_id": recommended_route_id,
            "restriction_verification_status": overall_verification_status,
            "warnings": warnings,
            "processing_metadata": timer.to_dict(),
            "routes": routes,
            "comparison": compared["comparison"],
            "alternatives_count": len(routes),
            "alternatives_notice": alternatives_notice,
            "truck_notice": truck_notice,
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
        # Fall back to SQLite when cache has expired
        db_journey = (
            Journey.objects.select_related("truck_profile")
            .prefetch_related("routes")
            .filter(journey_id=resolve_journey_uuid(journey_id))
            .first()
        )
        if db_journey is None or not db_journey.routes.exists():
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
        routes_by_id = {
            r.route_id: {
                "route_id": r.route_id,
                "route_name": r.route_name,
                "provider": r.provider,
                "distance_meters": r.distance_meters,
                "distance_km": r.distance_km,
                "duration_seconds": r.duration_seconds,
                "duration_minutes": r.duration_minutes,
                "duration_formatted": r.duration_formatted,
                "estimated_arrival_datetime": r.estimated_arrival_datetime.isoformat(),
                "summary": r.summary,
                "geometry": r.geometry,
                "steps": r.steps,
                "delta_distance_km": r.delta_distance_km,
                "delta_duration_minutes": r.delta_duration_minutes,
                "preliminary_score": r.preliminary_score,
                "badges": r.badges,
            }
            for r in db_journey.routes.all()
        }
        cached = {
            "journey": _serialize_journey_model(db_journey),
            "routes_by_id": routes_by_id,
            "selected_route_id": db_journey.selected_route_id,
        }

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

    Journey.objects.filter(journey_id=resolve_journey_uuid(journey_id)).update(
        selected_route_id=route_id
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
