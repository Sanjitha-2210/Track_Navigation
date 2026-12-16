"""API views for Module 04 Open-Meteo weather intelligence & risk analysis."""
import logging
from datetime import datetime

from django.conf import settings
from django.core.cache import cache
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from weather.serializers import WeatherAnalyzeRequestSerializer
from weather.services.checkpoint_service import sample_route_checkpoints
from weather.services.open_meteo_service import WeatherServiceError
from weather.services.provider import get_weather_provider
from weather.services.risk_engine_service import (
    analyze_route_weather_and_risk,
    recommend_safest_route,
)

logger = logging.getLogger("weather.views")


def _route_weather_cache_key(
    journey_id: str, interval_miles: int, load_weight_lb: float
) -> str:
    return f"routewise:weather:{journey_id}:{interval_miles}:{load_weight_lb}"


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
            "route_weather_cache_hit journey_id=%s interval_miles=%d routes=%d",
            journey_id,
            interval_miles,
            len(cached_weather["routes"]),
        )
        return Response(cached_weather, status=status.HTTP_200_OK)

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
        flat_weather, primary_heatmap_hours = provider.get_checkpoint_forecasts(
            flat_checkpoints, timezone_name=departure_tz
        )

        for route, cps, (start_i, end_i) in zip(
            routes, all_route_checkpoints, route_slices
        ):
            analyzed = analyze_route_weather_and_risk(
                route=route,
                checkpoints=cps,
                weather_list=flat_weather[start_i:end_i],
                load_weight_lb=load_weight_lb,
            )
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
        "weather_provider": provider.name,
        "attribution": provider.attribution,
        "routes": analyzed_routes,
        "recommendation": recommendation,
        "heatmap_hours": primary_heatmap_hours,
    }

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
