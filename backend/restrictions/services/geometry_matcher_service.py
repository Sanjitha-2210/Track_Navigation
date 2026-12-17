"""Spatial matching between restriction elements and route GeoJSON LineString geometry."""
import math
from typing import Any

from weather.services.checkpoint_service import haversine_meters

DEFAULT_MATCH_TOLERANCE_METERS = 50.0


def _point_to_segment_distance_meters(
    pt_lat: float,
    pt_lng: float,
    a_lng: float,
    a_lat: float,
    b_lng: float,
    b_lat: float,
) -> float:
    """Compute shortest distance in meters from a point to a [lng, lat] line segment."""
    cos_lat = math.cos(math.radians(pt_lat)) or 1e-6
    ax = (a_lng - pt_lng) * cos_lat
    ay = a_lat - pt_lat
    bx = (b_lng - pt_lng) * cos_lat
    by = b_lat - pt_lat

    dx = bx - ax
    dy = by - ay
    seg_len_sq = (dx * dx) + (dy * dy)
    if seg_len_sq <= 1e-18:
        return haversine_meters(pt_lng, pt_lat, a_lng, a_lat)

    t = max(0.0, min(1.0, -((ax * dx) + (ay * dy)) / seg_len_sq))
    proj_lng = a_lng + t * (b_lng - a_lng)
    proj_lat = a_lat + t * (b_lat - a_lat)
    return haversine_meters(pt_lng, pt_lat, proj_lng, proj_lat)


def point_to_polyline_distance_meters(
    lat: float, lng: float, coordinates: list[list[float]]
) -> float:
    """Compute minimum distance in meters from (lat, lng) to a GeoJSON LineString."""
    if len(coordinates) < 2:
        if len(coordinates) == 1:
            return haversine_meters(lng, lat, float(coordinates[0][0]), float(coordinates[0][1]))
        return float("inf")

    min_dist = float("inf")
    for i in range(len(coordinates) - 1):
        p1 = coordinates[i]
        p2 = coordinates[i + 1]
        dist = _point_to_segment_distance_meters(
            lat,
            lng,
            float(p1[0]),
            float(p1[1]),
            float(p2[0]),
            float(p2[1]),
        )
        if dist < min_dist:
            min_dist = dist
            if min_dist <= 1.0:
                break
    return round(min_dist, 2)


def extract_element_coordinates(element: dict[str, Any]) -> tuple[float, float] | None:
    """Extract (lat, lng) from an Overpass node or way/relation with center."""
    if "lat" in element and "lon" in element:
        return float(element["lat"]), float(element["lon"])
    center = element.get("center")
    if isinstance(center, dict) and "lat" in center and "lon" in center:
        return float(center["lat"]), float(center["lon"])
    return None


def match_restrictions_to_route(
    elements: list[dict[str, Any]],
    coordinates: list[list[float]],
    tolerance_meters: float = DEFAULT_MATCH_TOLERANCE_METERS,
) -> list[dict[str, Any]]:
    """Filter OSM elements to those spatially matched within tolerance of the route polyline."""
    if not elements or len(coordinates) < 2:
        return []

    matched: list[dict[str, Any]] = []
    for elem in elements:
        if not isinstance(elem, dict):
            continue
        coords = extract_element_coordinates(elem)
        if coords is None:
            continue
        lat, lng = coords
        dist_m = point_to_polyline_distance_meters(lat, lng, coordinates)
        if dist_m <= tolerance_meters:
            matched.append(
                {
                    **elem,
                    "_matched_lat": round(lat, 6),
                    "_matched_lng": round(lng, 6),
                    "_distance_from_route_m": dist_m,
                }
            )
    return matched
