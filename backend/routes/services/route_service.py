"""Route normalization, metric conversion, and ETA calculation service."""
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

ROUTE_LABELS = ("Route A", "Route B", "Route C")


def format_duration(seconds: float) -> str:
    """Format duration in seconds into human-readable hours and minutes."""
    total_minutes = max(1, int(round(seconds / 60.0)))
    hours, minutes = divmod(total_minutes, 60)
    if hours == 0:
        return f"{minutes}m"
    if minutes == 0:
        return f"{hours}h"
    return f"{hours}h {minutes}m"


def _extract_steps(legs: Any) -> list[dict[str, Any]]:
    """Extract normalized navigation steps from OSRM legs without inventing road names."""
    if not isinstance(legs, list):
        return []

    normalized_steps: list[dict[str, Any]] = []
    for leg in legs:
        if not isinstance(leg, dict):
            continue
        steps = leg.get("steps")
        if not isinstance(steps, list):
            continue
        for step in steps:
            if not isinstance(step, dict):
                continue
            maneuver = step.get("maneuver")
            if not isinstance(maneuver, dict):
                maneuver = {}
            normalized_steps.append(
                {
                    "road_name": str(step.get("name") or "").strip(),
                    "maneuver_type": str(maneuver.get("type") or "").strip(),
                    "maneuver_modifier": str(maneuver.get("modifier") or "").strip(),
                    "distance_meters": round(float(step.get("distance") or 0.0), 1),
                    "duration_seconds": round(float(step.get("duration") or 0.0), 1),
                }
            )
    return normalized_steps


def _extract_summary(legs: Any) -> str:
    if not isinstance(legs, list):
        return ""
    parts = [
        str(leg.get("summary") or "").strip()
        for leg in legs
        if isinstance(leg, dict) and str(leg.get("summary") or "").strip()
    ]
    return " → ".join(parts)


def process_osrm_routes(
    raw_routes: list[dict[str, Any]],
    departure_dt: datetime,
    departure_timezone: str,
    journey_id: str,
) -> list[dict[str, Any]]:
    """Normalize OSRM routes with metric conversions and timezone-aware ETAs."""
    tz = ZoneInfo(departure_timezone)
    localized_departure = departure_dt.astimezone(tz)

    processed: list[dict[str, Any]] = []
    for idx, raw in enumerate(raw_routes[:3]):
        distance_meters = round(float(raw["distance"]), 1)
        distance_km = round(distance_meters / 1000.0, 2)
        duration_seconds = round(float(raw["duration"]), 1)
        duration_minutes = round(duration_seconds / 60.0, 1)
        eta_dt = (localized_departure + timedelta(seconds=duration_seconds)).astimezone(
            tz
        )

        legs = raw.get("legs")
        route_letter = chr(ord("a") + idx)
        provider = str(raw.get("provider") or "osrm")
        routing_mode = str(raw.get("routing_mode") or (
            "truck" if provider == "valhalla" else "standard_driving"
        ))

        processed.append(
            {
                "route_id": f"{journey_id}-route-{route_letter}",
                "route_name": ROUTE_LABELS[idx],
                "provider": provider,
                "routing_mode": routing_mode,
                "distance_meters": distance_meters,
                "distance_km": distance_km,
                "duration_seconds": duration_seconds,
                "duration_minutes": duration_minutes,
                "duration_formatted": format_duration(duration_seconds),
                "estimated_arrival_datetime": eta_dt.isoformat(),
                "summary": _extract_summary(legs),
                "geometry": raw["geometry"],
                "steps": _extract_steps(legs),
            }
        )

    return processed
