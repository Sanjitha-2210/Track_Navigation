"""API views for Module 04 Open-Meteo weather intelligence & risk analysis."""
from concurrent.futures import ThreadPoolExecutor
import logging
from datetime import datetime

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from journeys.models import Journey
from journeys.persistence import (
    ensure_journey_record,
    resolve_journey_uuid,
    upsert_route_records,
)
from journeys.truck_profile import normalize_truck_profile
from journeys.views import _serialize_journey_model
from restrictions.models import RestrictionFinding, RoadHazardFinding
from restrictions.services.osm_restriction_provider import (
    RestrictionServiceError,
    fetch_restrictions_for_routes,
)
from restrictions.services.road_hazard_service import fetch_authority_hazards
from weather.models import RouteRecommendation, WeatherAnalysis, WeatherCheckpoint
from weather.serializers import WeatherAnalyzeRequestSerializer
from weather.services.checkpoint_service import sample_route_checkpoints
from weather.services.open_meteo_service import WeatherServiceError
from weather.services.provider import get_weather_metrics, get_weather_provider
from weather.services.risk_engine_service import (
    analyze_route_weather_and_risk,
    recommend_safest_route,
)
from weather.services.route_safety_service import RouteSafetyService

logger = logging.getLogger("weather.views")


def _route_weather_cache_key(
    journey_id: str, interval_miles: int, load_weight_lb: float
) -> str:
    return f"routewise:weather:v2:{journey_id}:{interval_miles}:{load_weight_lb}"


def _is_valid_cached_weather_response(
    cached: object,
    *,
    journey_id: str,
    interval_miles: int,
    load_weight_lb: float,
) -> bool:
    """Validate structure and key journey parameters of a cached weather analysis payload."""
    if not isinstance(cached, dict):
        return False
    if cached.get("success") is not True:
        return False
    if cached.get("journey_id") != journey_id:
        return False
    if cached.get("interval_miles") != interval_miles:
        return False
    try:
        if float(cached.get("load_weight_lb", -1)) != load_weight_lb:
            return False
    except (TypeError, ValueError):
        return False
    routes = cached.get("routes")
    recommendation = cached.get("recommendation")
    if not isinstance(routes, list) or not routes:
        return False
    if not isinstance(recommendation, dict):
        return False
    return True


@api_view(["POST"])
def analyze_weather_and_risk(request: Request) -> Response:
    """Sample checkpoints, fetch Open-Meteo forecasts, and rank routes by safety."""
    serializer = WeatherAnalyzeRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": "Invalid weather analysis request.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "fields": serializer.errors,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    journey_id = data["journey_id"].strip()
    interval_miles = int(data["interval_miles"])

    cached = cache.get(f"routewise:journey:{journey_id}")
    if isinstance(cached, dict):
        journey = cached.get("journey")
        routes = list((cached.get("routes_by_id") or {}).values())
    elif data.get("journey") and data.get("routes"):
        journey = data.get("journey")
        routes = data.get("routes")
    else:
        db_journey = None
        try:
            db_journey = (
                Journey.objects.select_related("truck_profile")
                .prefetch_related("routes")
                .filter(journey_id=resolve_journey_uuid(journey_id))
                .first()
            )
        except Exception:
            db_journey = None

        if db_journey is not None and db_journey.routes.exists():
            journey = _serialize_journey_model(db_journey)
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
                }
                for r in db_journey.routes.all()
            ]
        else:
            journey = data.get("journey")
            routes = data.get("routes")

    if not journey or not routes:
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

    try:
        departure_dt = datetime.fromisoformat(journey["departure_datetime"])
        departure_tz = journey["departure_timezone"]
        load_weight_lb = float(journey["load_weight_lb"])
    except (KeyError, TypeError, ValueError):
        return Response(
            {
                "success": False,
                "error": {
                    "code": "invalid_journey_context",
                    "message": "Journey departure time or load weight is invalid.",
                    "status": status.HTTP_400_BAD_REQUEST,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    weather_cache_key = _route_weather_cache_key(
        journey_id, interval_miles, load_weight_lb
    )
    cached_weather = cache.get(weather_cache_key)
    if _is_valid_cached_weather_response(
        cached_weather,
        journey_id=journey_id,
        interval_miles=interval_miles,
        load_weight_lb=load_weight_lb,
    ):
        logger.info(
            "route_weather_cache_hit journey_id=%s interval_miles=%d routes=%d "
            "cache=HIT coordinates=0 attempts=0 http_status=200 estimated_api_calls=0",
            journey_id,
            interval_miles,
            len(cached_weather["routes"]),
        )
        return Response(cached_weather, status=status.HTTP_200_OK)

    raw_truck_profile = journey.get("truck_profile") or request.data.get("truck_profile")
    include_restrictions = bool(raw_truck_profile) or bool(request.data.get("include_restrictions"))
    normalized_tp = (
        normalize_truck_profile(raw_truck_profile, fallback_load_weight_lb=load_weight_lb)
        if include_restrictions
        else None
    )

    analyzed_routes = []
    primary_heatmap_hours = []

    try:
        all_route_checkpoints: list[list[dict]] = []
        flat_checkpoints: list[dict] = []
        route_slices: list[tuple[int, int]] = []

        for route in routes:
            cps = sample_route_checkpoints(
                coordinates=route["geometry"]["coordinates"],
                total_distance_meters=float(route["distance_meters"]),
                total_duration_seconds=float(route["duration_seconds"]),
                departure_dt=departure_dt,
                departure_timezone=departure_tz,
                interval_miles=interval_miles,
            )
            start_i = len(flat_checkpoints)
            flat_checkpoints.extend(cps)
            end_i = len(flat_checkpoints)
            all_route_checkpoints.append(cps)
            route_slices.append((start_i, end_i))

        provider = get_weather_provider()

        def _fetch_weather():
            return provider.get_checkpoint_forecasts_with_meta(
                flat_checkpoints, timezone_name=departure_tz
            )

        def _fetch_restrictions():
            try:
                return fetch_restrictions_for_routes(routes), True, None
            except RestrictionServiceError as exc:
                return [], False, exc.message

        with ThreadPoolExecutor(max_workers=3) as executor:
            weather_future = executor.submit(_fetch_weather)
            restriction_future = executor.submit(_fetch_restrictions)
            authority_future = executor.submit(fetch_authority_hazards)
            flat_weather, primary_heatmap_hours, weather_meta = weather_future.result()
            raw_restriction_elements, restriction_provider_ok, restriction_provider_err = (
                restriction_future.result()
            )
            authority_hazards, authority_available = authority_future.result()

        weather_available = bool(weather_meta.get("weather_available", True))

        for route, cps, (start_i, end_i) in zip(
            routes, all_route_checkpoints, route_slices
        ):
            if weather_available:
                analyzed = analyze_route_weather_and_risk(
                    route=route,
                    checkpoints=cps,
                    weather_list=flat_weather[start_i:end_i],
                    load_weight_lb=load_weight_lb,
                )
            else:
                analyzed = {
                    "route_id": route["route_id"],
                    "route_name": route["route_name"],
                    "distance_km": route["distance_km"],
                    "duration_seconds": route["duration_seconds"],
                    "duration_formatted": route["duration_formatted"],
                    "estimated_arrival_datetime": route["estimated_arrival_datetime"],
                    "checkpoints": [],
                    "segments": [],
                    "risk_summary": {
                        "overall_risk_level": "UNKNOWN",
                        "average_risk_score": 0.0,
                        "severe_risk_miles": 0.0,
                        "high_risk_miles": 0.0,
                        "no_travel_miles": 0.0,
                        "weather_eligible": True,
                        "eligible": True,
                    },
                }

            rest_eval, hazard_eval, combined_assessment = RouteSafetyService.assess_route(
                route=route,
                analyzed_route=analyzed if weather_available else None,
                truck_profile=normalized_tp if include_restrictions else None,
                raw_elements=raw_restriction_elements,
                restriction_provider_ok=restriction_provider_ok,
                restriction_provider_err=restriction_provider_err,
                authority_hazards=authority_hazards,
                authority_available=authority_available,
                weather_available=weather_available,
            )
            if rest_eval is not None:
                analyzed["restrictions"] = rest_eval
                analyzed["risk_summary"]["weather_eligible"] = analyzed["risk_summary"].get(
                    "weather_eligible", analyzed["risk_summary"]["eligible"]
                )
                analyzed["risk_summary"]["restriction_eligible"] = rest_eval["eligible_for_truck"]
                analyzed["risk_summary"]["eligible"] = (
                    analyzed["risk_summary"]["eligible"] and rest_eval["eligible_for_truck"]
                )
            analyzed["road_hazards"] = hazard_eval
            analyzed["risk_assessment"] = combined_assessment
            analyzed["risk_assessment"]["weather_provider_meta"] = weather_meta
            analyzed_routes.append(analyzed)
    except WeatherServiceError as exc:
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

    recommendation = recommend_safest_route(analyzed_routes)
    rec_id = recommendation.get("recommended_route_id")

    for r in analyzed_routes:
        r["is_recommended_safe_route"] = r["route_id"] == rec_id

    result_payload = {
        "success": True,
        "journey_id": journey_id,
        "interval_miles": interval_miles,
        "load_weight_lb": load_weight_lb,
        "weather_provider": weather_meta["provider_used"],
        "fallback_used": weather_meta["fallback_used"],
        "provider_status": weather_meta["provider_status"],
        "attribution": weather_meta["source_attribution"],
        "weather_metrics": get_weather_metrics(),
        "routes": analyzed_routes,
        "recommendation": recommendation,
        "heatmap_hours": primary_heatmap_hours,
    }

    with transaction.atomic():
        db_journey = ensure_journey_record(journey_id, journey)
        db_routes = upsert_route_records(db_journey, routes)
        routes_by_id = {r.route_id: r for r in db_routes}

        for r in analyzed_routes:
            route_obj = routes_by_id[r["route_id"]]
            rs = r["risk_summary"]
            analysis_obj, _ = WeatherAnalysis.objects.update_or_create(
                route=route_obj,
                interval_miles=interval_miles,
                load_weight_lb=load_weight_lb,
                defaults={
                    "journey": db_journey,
                    "weather_provider": weather_meta["provider_used"],
                    "attribution": weather_meta["source_attribution"],
                    "overall_risk_level": rs["overall_risk_level"],
                    "average_risk_score": rs["average_risk_score"],
                    "severe_risk_miles": rs["severe_risk_miles"],
                    "high_risk_miles": rs["high_risk_miles"],
                    "no_travel_miles": rs["no_travel_miles"],
                    "weather_eligible": rs.get("weather_eligible", rs["eligible"]),
                    "restriction_eligible": rs.get("restriction_eligible", True),
                    "eligible": rs["eligible"],
                    "segments": r.get("segments") or [],
                    "heatmap_hours": primary_heatmap_hours,
                    "combined_assessment": r.get("risk_assessment") or {},
                },
            )
            analysis_obj.checkpoints.all().delete()
            WeatherCheckpoint.objects.bulk_create(
                [
                    WeatherCheckpoint(
                        analysis=analysis_obj,
                        checkpoint_index=cp["checkpoint_index"],
                        mile_marker=cp["mile_marker"],
                        latitude=cp["latitude"],
                        longitude=cp["longitude"],
                        eta_datetime=datetime.fromisoformat(cp["eta_datetime"]),
                        temperature_c=cp["weather"].get("temperature_c"),
                        temperature_f=cp["weather"].get("temperature_f"),
                        wind_speed_mph=cp["weather"].get("wind_speed_mph", 0.0),
                        wind_gusts_mph=cp["weather"].get("wind_gusts_mph", 0.0),
                        rain_in_hr=cp["weather"].get("rain_in_hr", 0.0),
                        snowfall_in_hr=cp["weather"].get("snowfall_in_hr", 0.0),
                        weather_code=cp["weather"].get("weather_code", 0),
                        risk_level=cp["risk"]["risk_level"],
                        risk_score=cp["risk"]["risk_score"],
                        risk_reasons=cp["risk"].get("reasons") or [],
                    )
                    for cp in r["checkpoints"]
                ]
            )

            rest = r.get("restrictions")
            if isinstance(rest, dict):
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

            hazards_payload = r.get("road_hazards")
            if isinstance(hazards_payload, dict):
                RoadHazardFinding.objects.filter(route=route_obj).delete()
                for haz in hazards_payload.get("hazards") or []:
                    try:
                        last_upd = datetime.fromisoformat(str(haz.get("last_updated")))
                    except (TypeError, ValueError):
                        last_upd = datetime.now().astimezone()
                    RoadHazardFinding.objects.update_or_create(
                        route=route_obj,
                        hazard_id=str(haz.get("hazard_id") or "unknown")[:140],
                        hazard_type=str(haz.get("type") or "HAZARD")[:60],
                        defaults={
                            "journey": db_journey,
                            "latitude": float(haz.get("latitude") or 0.0),
                            "longitude": float(haz.get("longitude") or 0.0),
                            "severity": str(haz.get("severity") or "MEDIUM")[:20],
                            "source": str(haz.get("source") or "osm_overpass")[:60],
                            "verification_status": str(haz.get("verification_status") or "VERIFIED")[:30],
                            "last_updated": last_upd,
                            "distance_from_route_m": haz.get("distance_from_route_m"),
                            "road_name": str(haz.get("road_name") or "")[:255],
                            "description": str(haz.get("description") or ""),
                        },
                    )

        rec_route_obj = routes_by_id.get(rec_id) if rec_id else None
        rec_rest = (
            next((r.get("restrictions") for r in analyzed_routes if r["route_id"] == rec_id), None)
            if rec_id
            else None
        )
        RouteRecommendation.objects.update_or_create(
            journey=db_journey,
            interval_miles=interval_miles,
            defaults={
                "recommended_route": rec_route_obj,
                "no_suitable_route": bool(recommendation.get("no_suitable_route", False)),
                "reason": str(recommendation.get("reason") or ""),
                "ranking_criteria": recommendation.get("ranking_criteria") or [],
                "restriction_status": (rec_rest or {}).get("status", "UNKNOWN"),
                "data_coverage": recommendation.get("data_coverage", (rec_rest or {}).get("data_coverage", "UNKNOWN")),
                "recommendation_payload": recommendation,
            },
        )

    if weather_meta.get("weather_available") and (
        not include_restrictions or restriction_provider_ok
    ):
        cache_ttl = int(getattr(settings, "OPEN_METEO_CACHE_TTL_SECONDS", 900))
        cache.set(weather_cache_key, result_payload, timeout=cache_ttl)

    return Response(result_payload, status=status.HTTP_200_OK)


@api_view(["GET"])
def point_weather_forecast(request: Request) -> Response:
    """Fetch Open-Meteo current, hourly, and daily forecast for a coordinate pair."""
    lat = request.query_params.get("lat")
    lng = request.query_params.get("lng")
    tz_name = request.query_params.get("tz", "Asia/Kolkata")

    try:
        provider = get_weather_provider()
        forecast = provider.get_point_forecast(
            latitude=lat,  # type: ignore[arg-type]
            longitude=lng,  # type: ignore[arg-type]
            timezone_name=tz_name,
        )
    except WeatherServiceError as exc:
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

    return Response(
        {
            "success": True,
            "forecast": forecast,
        },
        status=status.HTTP_200_OK,
    )
