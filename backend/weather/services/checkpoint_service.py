"""Distance-based checkpoint sampling along a GeoJSON LineString route."""
import math
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

METERS_PER_MILE = 1609.344
MAX_CHECKPOINTS_PER_ROUTE = 12


def haversine_meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Calculate great-circle distance in meters between two [lng, lat] points."""
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def sample_route_checkpoints(
    coordinates: list[list[float]],
    total_distance_meters: float,
    total_duration_seconds: float,
    departure_dt: datetime,
    departure_timezone: str,
    interval_miles: int = 25,
) -> list[dict[str, Any]]:
    """Sample route coordinates at configurable mile intervals with estimated ETAs."""
    if len(coordinates) < 2:
        return []

    tz = ZoneInfo(departure_timezone)
    localized_dep = departure_dt.astimezone(tz)

    # Compute cumulative geometric distances along the polyline
    cum_distances: list[float] = [0.0]
    for i in range(1, len(coordinates)):
        prev = coordinates[i - 1]
        curr = coordinates[i]
        seg = haversine_meters(float(prev[0]), float(prev[1]), float(curr[0]), float(curr[1]))
        cum_distances.append(cum_distances[-1] + seg)

    geom_total = cum_distances[-1] or 1.0
    effective_total_meters = (
        float(total_distance_meters) if total_distance_meters > 0 else geom_total
    )
    total_miles = effective_total_meters / METERS_PER_MILE

    # Build target mile markers (0, interval, 2*interval, ..., total_miles)
    target_miles: list[float] = [0.0]
    step_miles = float(interval_miles)
    if total_miles / step_miles > MAX_CHECKPOINTS_PER_ROUTE - 2:
        step_miles = total_miles / (MAX_CHECKPOINTS_PER_ROUTE - 2)

    m = step_miles
    while m < total_miles - 0.5:
        target_miles.append(round(m, 2))
        m += step_miles
    target_miles.append(round(total_miles, 2))

    checkpoints: list[dict[str, Any]] = []
    seg_idx = 1

    for idx, mile in enumerate(target_miles):
        ratio = min(1.0, max(0.0, mile / total_miles)) if total_miles > 0 else 0.0
        target_geom_dist = ratio * geom_total

        while seg_idx < len(cum_distances) - 1 and cum_distances[seg_idx] < target_geom_dist:
            seg_idx += 1

        prev_dist = cum_distances[seg_idx - 1]
        next_dist = cum_distances[seg_idx]
        seg_span = next_dist - prev_dist
        t = (target_geom_dist - prev_dist) / seg_span if seg_span > 0 else 0.0
        t = min(1.0, max(0.0, t))

        p1 = coordinates[seg_idx - 1]
        p2 = coordinates[seg_idx]
        lng = float(p1[0]) + t * (float(p2[0]) - float(p1[0]))
        lat = float(p1[1]) + t * (float(p2[1]) - float(p1[1]))

        eta_dt = (localized_dep + timedelta(seconds=ratio * total_duration_seconds)).astimezone(tz)

        checkpoints.append(
            {
                "checkpoint_index": idx,
                "mile_marker": mile,
                "latitude": round(lat, 5),
                "longitude": round(lng, 5),
                "eta_datetime": eta_dt.isoformat(),
                "coord_index": seg_idx,
            }
        )

    return checkpoints
