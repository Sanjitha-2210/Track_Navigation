"""Preliminary distance & duration route comparison service (Module 03).

Scoring transparency:
- Each route is compared on two objective metrics:
  1. Normalized distance ratio: route.distance_meters / min_distance_meters
  2. Normalized duration ratio: route.duration_seconds / min_duration_seconds
- Balanced preliminary score = 0.5 * distance_ratio + 0.5 * duration_ratio (lower is better).
- Weather risk and truck-safety rankings are intentionally excluded here and
  deferred to Module 04+.
"""
from typing import Any


def compare_routes(routes: list[dict[str, Any]]) -> dict[str, Any]:
    """Rank and annotate routes by shortest distance, fastest time, and balanced score."""
    if not routes:
        return {
            "routes": [],
            "comparison": {
                "shortest_route_id": None,
                "fastest_route_id": None,
                "preliminary_recommended_route_id": None,
                "scoring_method": "50% normalized distance + 50% normalized duration (preliminary)",
            },
        }

    min_distance = min(r["distance_meters"] for r in routes) or 1.0
    min_duration = min(r["duration_seconds"] for r in routes) or 1.0

    shortest_route = min(routes, key=lambda r: r["distance_meters"])
    fastest_route = min(routes, key=lambda r: r["duration_seconds"])

    scored_routes: list[tuple[float, dict[str, Any]]] = []
    for route in routes:
        dist_ratio = route["distance_meters"] / min_distance
        dur_ratio = route["duration_seconds"] / min_duration
        score = round(0.5 * dist_ratio + 0.5 * dur_ratio, 4)
        scored_routes.append((score, route))

    recommended_route = min(scored_routes, key=lambda pair: pair[0])[1]

    annotated: list[dict[str, Any]] = []
    for score, route in scored_routes:
        badges: list[str] = []
        if route["route_id"] == fastest_route["route_id"]:
            badges.append("Fastest")
        if route["route_id"] == shortest_route["route_id"]:
            badges.append("Shortest")
        if route["route_id"] == recommended_route["route_id"]:
            badges.append("Preliminary Pick")

        annotated.append(
            {
                **route,
                "delta_distance_km": round(
                    route["distance_km"] - shortest_route["distance_km"], 2
                ),
                "delta_duration_minutes": round(
                    route["duration_minutes"] - fastest_route["duration_minutes"], 1
                ),
                "preliminary_score": score,
                "badges": badges,
            }
        )

    return {
        "routes": annotated,
        "comparison": {
            "shortest_route_id": shortest_route["route_id"],
            "fastest_route_id": fastest_route["route_id"],
            "preliminary_recommended_route_id": recommended_route["route_id"],
            "scoring_method": "50% normalized distance + 50% normalized duration (preliminary; weather risk deferred to Module 04)",
        },
    }
