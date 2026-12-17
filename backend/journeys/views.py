"""API views for Module 02 journey validation, truck profiles, and journey history."""
from typing import Any

from django.db import transaction
from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from journeys.models import Journey, TruckProfile
from journeys.persistence import (
    create_truck_profile_record,
    ensure_journey_record,
)
from journeys.serializers import JourneyValidateRequestSerializer, TruckProfileSerializer
from journeys.services import build_validated_journey
from journeys.truck_profile import normalize_truck_profile
from restrictions.models import RestrictionFinding
from weather.models import RouteRecommendation, WeatherAnalysis


def _serialize_truck_profile_model(tp: TruckProfile) -> dict[str, Any]:
    return {
        "id": str(tp.id),
        "name": tp.name,
        "truck_type": tp.truck_type,
        "height_m": tp.height_m,
        "width_m": tp.width_m,
        "length_m": tp.length_m,
        "tare_weight_kg": tp.tare_weight_kg,
        "payload_capacity_kg": tp.payload_capacity_kg,
        "actual_payload_kg": tp.actual_payload_kg,
        "gross_weight_kg": tp.gross_weight_kg,
        "effective_gvw_kg": tp.effective_gvw_kg,
        "effective_gvw_lb": tp.effective_gvw_lb,
        "axle_count": tp.axle_count,
        "max_axle_load_kg": tp.max_axle_load_kg,
        "is_loaded": tp.is_loaded,
        "dimensions_specified": tp.dimensions_specified,
        "created_at": tp.created_at.isoformat(),
    }


def _serialize_journey_model(journey: Journey) -> dict[str, Any]:
    return {
        "journey_id": str(journey.journey_id),
        "origin": journey.origin_data
        or {
            "id": journey.origin_id,
            "name": journey.origin_name,
            "latitude": journey.origin_latitude,
            "longitude": journey.origin_longitude,
        },
        "destination": journey.destination_data
        or {
            "id": journey.destination_id,
            "name": journey.destination_name,
            "latitude": journey.destination_latitude,
            "longitude": journey.destination_longitude,
        },
        "departure_datetime": journey.departure_datetime.isoformat(),
        "departure_timezone": journey.departure_timezone,
        "load_weight_lb": journey.load_weight_lb,
        "truck_profile": _serialize_truck_profile_model(journey.truck_profile),
        "selected_route_id": journey.selected_route_id,
        "validation_status": journey.validation_status,
        "created_at": journey.created_at.isoformat(),
    }


@api_view(["POST"])
def validate_journey(request: Request) -> Response:
    """Validate journey parameters, persist TruckProfile & Journey to SQLite, and return payload."""
    serializer = JourneyValidateRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": "Please correct the highlighted journey fields.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "fields": serializer.errors,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    journey = build_validated_journey(serializer.validated_data)
    with transaction.atomic():
        db_journey = ensure_journey_record(journey["journey_id"], journey)
        journey["truck_profile"]["id"] = str(db_journey.truck_profile_id)

    return Response(
        {
            "success": True,
            "message": "Journey details validated successfully.",
            "journey": journey,
            "next_step": "route_generation",
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET", "POST"])
def truck_profiles_collection(request: Request) -> Response:
    """List saved truck profiles or create a new persistent TruckProfile."""
    if request.method == "GET":
        qs = TruckProfile.objects.all()
        if str(request.query_params.get("named_only", "")).lower() == "true":
            qs = qs.exclude(name="")
        profiles = qs[:50]
        return Response(
            {
                "success": True,
                "count": len(profiles),
                "truck_profiles": [_serialize_truck_profile_model(tp) for tp in profiles],
            },
            status=status.HTTP_200_OK,
        )

    serializer = TruckProfileSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": "Invalid truck profile data.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "fields": serializer.errors,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    norm = normalize_truck_profile(serializer.validated_data)
    name = str(request.data.get("name") or "").strip()[:120]
    tp = create_truck_profile_record(norm, name=name)
    return Response(
        {
            "success": True,
            "truck_profile": _serialize_truck_profile_model(tp),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET", "PUT", "PATCH", "DELETE"])
def truck_profile_detail(request: Request, profile_id: str) -> Response:
    """Retrieve, update, or delete a saved TruckProfile by UUID."""
    tp = TruckProfile.objects.filter(id=profile_id).first()
    if tp is None:
        return Response(
            {
                "success": False,
                "error": {
                    "code": "truck_profile_not_found",
                    "message": "Truck profile not found.",
                    "status": status.HTTP_404_NOT_FOUND,
                },
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    if request.method == "DELETE":
        try:
            tp.delete()
        except ProtectedError:
            # Preserve historical Journey FK integrity while removing from named fleet list.
            tp.name = ""
            tp.save(update_fields=["name", "updated_at"])
        return Response(
            {
                "success": True,
                "deleted_id": str(profile_id),
            },
            status=status.HTTP_200_OK,
        )

    if request.method in ("PUT", "PATCH"):
        serializer = TruckProfileSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "validation_error",
                        "message": "Invalid truck profile data.",
                        "status": status.HTTP_400_BAD_REQUEST,
                        "fields": serializer.errors,
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        norm = normalize_truck_profile(serializer.validated_data)
        if "name" in request.data:
            tp.name = str(request.data.get("name") or "").strip()[:120]
        tp.truck_type = norm.get("truck_type", tp.truck_type)
        tp.height_m = norm.get("height_m")
        tp.width_m = norm.get("width_m")
        tp.length_m = norm.get("length_m")
        tp.tare_weight_kg = norm.get("tare_weight_kg")
        tp.payload_capacity_kg = norm.get("payload_capacity_kg")
        tp.actual_payload_kg = norm.get("actual_payload_kg")
        tp.gross_weight_kg = norm.get("gross_weight_kg")
        tp.effective_gvw_kg = float(norm.get("effective_gvw_kg") or 0.0)
        tp.effective_gvw_lb = float(norm.get("effective_gvw_lb") or 0.0)
        tp.axle_count = norm.get("axle_count")
        tp.max_axle_load_kg = norm.get("max_axle_load_kg")
        tp.is_loaded = bool(norm.get("is_loaded", True))
        tp.dimensions_specified = bool(norm.get("dimensions_specified", False))
        tp.save()

    return Response(
        {
            "success": True,
            "truck_profile": _serialize_truck_profile_model(tp),
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
def list_journeys(request: Request) -> Response:
    """List saved journey history ordered newest-first."""
    journeys = Journey.objects.select_related("truck_profile").prefetch_related("routes")[:50]
    items = []
    for j in journeys:
        rec = RouteRecommendation.objects.filter(journey=j).first()
        items.append(
            {
                **_serialize_journey_model(j),
                "routes_count": j.routes.count(),
                "latest_recommendation": {
                    "recommended_route_id": rec.recommended_route_id,
                    "no_suitable_route": rec.no_suitable_route,
                    "reason": rec.reason,
                    "interval_miles": rec.interval_miles,
                }
                if rec
                else None,
            }
        )
    return Response(
        {
            "success": True,
            "count": len(items),
            "journeys": items,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
def retrieve_journey(request: Request, journey_id: str) -> Response:
    """Retrieve a saved journey, its truck profile, candidate routes, and recommendation."""
    journey = (
        Journey.objects.select_related("truck_profile")
        .prefetch_related("routes")
        .filter(journey_id=journey_id)
        .first()
    )
    if journey is None:
        return Response(
            {
                "success": False,
                "error": {
                    "code": "journey_not_found",
                    "message": "Journey not found.",
                    "status": status.HTTP_404_NOT_FOUND,
                },
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    routes = [
        {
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
        for r in journey.routes.all()
    ]
    rec = RouteRecommendation.objects.filter(journey=journey).first()

    return Response(
        {
            "success": True,
            "journey": _serialize_journey_model(journey),
            "routes": routes,
            "recommendation": {
                "recommended_route_id": rec.recommended_route_id,
                "no_suitable_route": rec.no_suitable_route,
                "reason": rec.reason,
                "ranking_criteria": rec.ranking_criteria,
                "interval_miles": rec.interval_miles,
            }
            if rec
            else None,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
def retrieve_journey_analysis(request: Request, journey_id: str) -> Response:
    """Retrieve persisted weather analyses, checkpoints, restriction findings, and recommendation."""
    journey = Journey.objects.select_related("truck_profile").filter(journey_id=journey_id).first()
    if journey is None:
        return Response(
            {
                "success": False,
                "error": {
                    "code": "journey_not_found",
                    "message": "Journey not found.",
                    "status": status.HTTP_404_NOT_FOUND,
                },
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    analyses = (
        WeatherAnalysis.objects.select_related("route")
        .prefetch_related("checkpoints")
        .filter(journey=journey)
    )
    findings_by_route: dict[str, list[dict[str, Any]]] = {}
    for f in RestrictionFinding.objects.filter(journey=journey):
        findings_by_route.setdefault(f.route_id, []).append(
            {
                "source_id": f.source_id,
                "source": f.source,
                "attribution": f.attribution,
                "restriction_type": f.restriction_type,
                "status": f.status,
                "severity": f.severity,
                "road_name": f.road_name,
                "latitude": f.latitude,
                "longitude": f.longitude,
                "distance_from_route_m": f.distance_from_route_m,
                "truck_value": f.truck_value,
                "limit_value": f.limit_value,
                "unit": f.unit,
                "message": f.message,
            }
        )

    route_analyses = []
    for a in analyses:
        route_analyses.append(
            {
                "route_id": a.route_id,
                "route_name": a.route.route_name,
                "interval_miles": a.interval_miles,
                "load_weight_lb": a.load_weight_lb,
                "risk_summary": {
                    "overall_risk_level": a.overall_risk_level,
                    "average_risk_score": a.average_risk_score,
                    "severe_risk_miles": a.severe_risk_miles,
                    "high_risk_miles": a.high_risk_miles,
                    "no_travel_miles": a.no_travel_miles,
                    "weather_eligible": a.weather_eligible,
                    "restriction_eligible": a.restriction_eligible,
                    "eligible": a.eligible,
                },
                "checkpoints": [
                    {
                        "checkpoint_index": cp.checkpoint_index,
                        "mile_marker": cp.mile_marker,
                        "latitude": cp.latitude,
                        "longitude": cp.longitude,
                        "eta_datetime": cp.eta_datetime.isoformat(),
                        "temperature_c": cp.temperature_c,
                        "temperature_f": cp.temperature_f,
                        "wind_speed_mph": cp.wind_speed_mph,
                        "wind_gusts_mph": cp.wind_gusts_mph,
                        "rain_in_hr": cp.rain_in_hr,
                        "snowfall_in_hr": cp.snowfall_in_hr,
                        "weather_code": cp.weather_code,
                        "risk_level": cp.risk_level,
                        "risk_score": cp.risk_score,
                        "reasons": cp.risk_reasons,
                    }
                    for cp in a.checkpoints.all()
                ],
                "segments": a.segments,
                "risk_assessment": a.combined_assessment,
                "restriction_findings": findings_by_route.get(a.route_id, []),
            }
        )

    rec = RouteRecommendation.objects.filter(journey=journey).first()
    return Response(
        {
            "success": True,
            "journey_id": str(journey.journey_id),
            "routes": route_analyses,
            "recommendation": (
                rec.recommendation_payload
                if isinstance(rec.recommendation_payload, dict) and rec.recommendation_payload
                else {
                    "recommended_route_id": rec.recommended_route_id,
                    "no_suitable_route": rec.no_suitable_route,
                    "reason": rec.reason,
                    "ranking_criteria": rec.ranking_criteria,
                    "restriction_status": rec.restriction_status,
                    "data_coverage": rec.data_coverage,
                    "interval_miles": rec.interval_miles,
                }
            )
            if rec
            else None,
        },
        status=status.HTTP_200_OK,
    )
