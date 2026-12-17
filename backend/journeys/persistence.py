"""Transactional SQLite persistence helpers shared across Modules 02-05."""
from datetime import datetime
from typing import Any
import uuid

from django.db import transaction

from journeys.models import Journey, TruckProfile
from journeys.truck_profile import normalize_truck_profile
from routes.models import Route


def create_truck_profile_record(
    normalized_profile: dict[str, Any], name: str = ""
) -> TruckProfile:
    """Persist a normalized TruckProfile row."""
    return TruckProfile.objects.create(
        name=name.strip(),
        truck_type=normalized_profile.get("truck_type", "semi_trailer"),
        height_m=normalized_profile.get("height_m"),
        width_m=normalized_profile.get("width_m"),
        length_m=normalized_profile.get("length_m"),
        tare_weight_kg=normalized_profile.get("tare_weight_kg"),
        payload_capacity_kg=normalized_profile.get("payload_capacity_kg"),
        actual_payload_kg=normalized_profile.get("actual_payload_kg"),
        gross_weight_kg=normalized_profile.get("gross_weight_kg"),
        effective_gvw_kg=float(normalized_profile.get("effective_gvw_kg") or 0.0),
        effective_gvw_lb=float(normalized_profile.get("effective_gvw_lb") or 0.0),
        axle_count=normalized_profile.get("axle_count"),
        max_axle_load_kg=normalized_profile.get("max_axle_load_kg"),
        is_loaded=bool(normalized_profile.get("is_loaded", True)),
        dimensions_specified=bool(normalized_profile.get("dimensions_specified", False)),
    )


def resolve_journey_uuid(raw_id: str) -> uuid.UUID:
    """Parse a UUID string or deterministically map a non-UUID journey ID to UUID5."""
    try:
        return uuid.UUID(str(raw_id))
    except (ValueError, TypeError):
        return uuid.uuid5(uuid.NAMESPACE_URL, f"routewise:journey:{raw_id}")


def ensure_journey_record(
    journey_id: str, journey_data: dict[str, Any]
) -> Journey:
    """Fetch existing Journey by UUID or create it atomically from validated dict."""
    target_uuid = resolve_journey_uuid(journey_id)
    existing = Journey.objects.select_related("truck_profile").filter(journey_id=target_uuid).first()
    if existing is not None:
        return existing

    raw_tp = journey_data.get("truck_profile")
    load_lb = float(journey_data.get("load_weight_lb") or 0.0)
    norm_tp = normalize_truck_profile(raw_tp, fallback_load_weight_lb=load_lb)
    origin = journey_data.get("origin") or {}
    dest = journey_data.get("destination") or {}
    dep_raw = journey_data.get("departure_datetime")
    dep_dt = datetime.fromisoformat(dep_raw) if isinstance(dep_raw, str) else dep_raw

    with transaction.atomic():
        tp = create_truck_profile_record(norm_tp)
        journey, _ = Journey.objects.get_or_create(
            journey_id=target_uuid,
            defaults={
                "truck_profile": tp,
                "origin_id": str(origin.get("id") or "origin"),
                "origin_name": str(origin.get("name") or "Origin"),
                "origin_latitude": float(origin.get("latitude") or 0.0),
                "origin_longitude": float(origin.get("longitude") or 0.0),
                "origin_data": origin,
                "destination_id": str(dest.get("id") or "destination"),
                "destination_name": str(dest.get("name") or "Destination"),
                "destination_latitude": float(dest.get("latitude") or 0.0),
                "destination_longitude": float(dest.get("longitude") or 0.0),
                "destination_data": dest,
                "departure_datetime": dep_dt,
                "departure_timezone": str(journey_data.get("departure_timezone") or "UTC"),
                "load_weight_lb": load_lb or norm_tp["effective_gvw_lb"],
                "validation_status": "valid",
            },
        )
        return journey


def upsert_route_records(journey: Journey, routes: list[dict[str, Any]]) -> list[Route]:
    """Idempotently save candidate Route rows for a Journey."""
    saved: list[Route] = []
    with transaction.atomic():
        for r in routes:
            eta_raw = r.get("estimated_arrival_datetime")
            eta_dt = datetime.fromisoformat(eta_raw) if isinstance(eta_raw, str) else eta_raw
            route_obj, _ = Route.objects.update_or_create(
                route_id=str(r["route_id"]),
                defaults={
                    "journey": journey,
                    "route_name": str(r.get("route_name") or "Route"),
                    "provider": str(r.get("provider") or "osrm"),
                    "routing_mode": str(r.get("routing_mode") or "standard_driving"),
                    "restriction_verification_status": str(
                        r.get("restriction_verification_status")
                        or (r.get("restrictions") or {}).get("verification_status")
                        or "UNKNOWN"
                    ),
                    "warnings": r.get("warnings") or [],
                    "distance_meters": float(r.get("distance_meters") or 0.0),
                    "distance_km": float(r.get("distance_km") or 0.0),
                    "duration_seconds": float(r.get("duration_seconds") or 0.0),
                    "duration_minutes": float(r.get("duration_minutes") or 0.0),
                    "duration_formatted": str(r.get("duration_formatted") or ""),
                    "estimated_arrival_datetime": eta_dt,
                    "summary": str(r.get("summary") or ""),
                    "geometry": r.get("geometry") or {},
                    "steps": r.get("steps") or [],
                    "delta_distance_km": float(r.get("delta_distance_km") or 0.0),
                    "delta_duration_minutes": float(r.get("delta_duration_minutes") or 0.0),
                    "preliminary_score": float(r.get("preliminary_score") or 0.0),
                    "badges": r.get("badges") or [],
                },
            )
            saved.append(route_obj)
    return saved
