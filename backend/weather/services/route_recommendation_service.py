"""Module 07 — Intelligent Route Recommendation Engine.

Consumes Module 06 per-route risk assessments and produces a deterministic,
transparent recommendation that:
1. Excludes all INELIGIBLE routes (truck restriction VIOLATION or weather No Travel).
2. Ranks eligible routes by overall risk -> weather risk -> truck compatibility & hazards
   -> data coverage -> risk score -> travel time -> distance.
3. Never treats UNKNOWN restriction data as SAFE and reduces confidence accordingly.
4. Returns NO_SUITABLE_ROUTE with actionable guidance when all routes are INELIGIBLE.
"""
from typing import Any

from weather.services.risk_assessment_service import assess_route_risk

RISK_RANK = {
    "LOW": 0,
    "MEDIUM": 1,
    "HIGH": 2,
    "UNKNOWN": 3,
    "CRITICAL": 4,
}

TRUCK_STATUS_RANK = {
    "COMPATIBLE": 0,
    "WARNING": 1,
    "UNKNOWN": 2,
    "VIOLATION": 3,
}

COVERAGE_RANK = {
    "COMPLETE": 0,
    "PARTIAL": 1,
    "UNKNOWN": 2,
}

RANKING_CRITERIA = [
    "1. Route eligibility (0 truck restriction violations, 0 weather No Travel miles)",
    "2. Lowest overall risk & weather risk level",
    "3. Truck compatibility & road hazard risk",
    "4. Restriction data coverage & confidence",
    "5. Combined risk score, travel time & distance (secondary)",
]


def _ensure_assessment(route: dict[str, Any]) -> dict[str, Any]:
    ra = route.get("risk_assessment")
    if isinstance(ra, dict) and "overall_risk_level" in ra:
        return ra
    return assess_route_risk(
        analyzed_route=route,
        restriction_eval=route.get("restrictions"),
        weather_available=bool(route.get("checkpoints")),
    )


def recommend_route_from_assessments(
    analyzed_routes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Rank candidate routes using Module 06 assessments and return full Module 07 output."""
    if not analyzed_routes:
        return {
            "recommended_route_id": None,
            "route_name": None,
            "recommendation_status": "NO_SUITABLE_ROUTE",
            "no_suitable_route": True,
            "confidence": "LOW",
            "data_coverage": "UNKNOWN",
            "ranking_score": None,
            "reason": "No candidate routes are available for recommendation.",
            "selection_reasons": [],
            "rejected_routes": [],
            "ranked_routes": [],
            "warnings": [],
            "unknown_info": ["No route data available."],
            "ranking_criteria": RANKING_CRITERIA,
        }

    assessed_pairs = [(r, _ensure_assessment(r)) for r in analyzed_routes]

    def _sort_key(pair: tuple[dict[str, Any], dict[str, Any]]) -> tuple:
        r, ra = pair
        eligible_rank = 0 if ra["eligibility"] == "ELIGIBLE" else 1
        overall_rank = RISK_RANK.get(ra["overall_risk_level"], 3)
        weather_rank = RISK_RANK.get(ra["weather_risk"]["level"], 3)
        truck_rank = TRUCK_STATUS_RANK.get(ra["truck_compatibility"]["status"], 2)
        hazard_rank = RISK_RANK.get(ra["road_hazard_risk"]["level"], 3)
        cov_rank = COVERAGE_RANK.get(ra["data_coverage"]["status"], 2)
        rest_cov_rank = COVERAGE_RANK.get(ra["data_coverage"]["restrictions_coverage"], 2)
        score = float(ra["risk_score"]) if ra["risk_score"] is not None else 50.0
        dur = float(r.get("duration_seconds") or 0.0)
        dist = float(r.get("distance_km") or 0.0)
        return (
            eligible_rank,
            overall_rank,
            weather_rank,
            truck_rank,
            hazard_rank,
            cov_rank,
            rest_cov_rank,
            score,
            dur,
            dist,
        )

    sorted_pairs = sorted(assessed_pairs, key=_sort_key)
    eligible_pairs = [(r, ra) for r, ra in sorted_pairs if ra["eligibility"] == "ELIGIBLE"]

    ranked_routes = [
        {
            "rank": idx + 1,
            "route_id": r["route_id"],
            "route_name": r["route_name"],
            "eligibility": ra["eligibility"],
            "overall_risk_level": ra["overall_risk_level"],
            "weather_level": ra["weather_risk"]["level"],
            "truck_status": ra["truck_compatibility"]["status"],
            "hazard_level": ra["road_hazard_risk"]["level"],
            "data_coverage": ra["data_coverage"]["status"],
            "restrictions_coverage": ra["data_coverage"]["restrictions_coverage"],
            "risk_score": ra["risk_score"],
            "distance_km": r.get("distance_km", 0.0),
            "duration_formatted": r.get("duration_formatted", ""),
        }
        for idx, (r, ra) in enumerate(sorted_pairs)
    ]

    if not eligible_pairs:
        rejected_routes = []
        all_warnings: list[str] = []
        unknown_info: list[str] = []
        summary_parts: list[str] = []

        for r, ra in sorted_pairs:
            reasons = ra.get("reasons") or ["Route is ineligible."]
            rejected_routes.append(
                {
                    "route_id": r["route_id"],
                    "route_name": r["route_name"],
                    "eligibility": "INELIGIBLE",
                    "overall_risk_level": ra["overall_risk_level"],
                    "reasons": reasons,
                }
            )
            summary_parts.append(f"{r['route_name']}: {'; '.join(reasons[:2])}")
            for w in ra.get("warnings") or []:
                if w not in all_warnings:
                    all_warnings.append(w)
            if ra["data_coverage"]["restrictions_coverage"] == "UNKNOWN":
                unknown_info.append(
                    f"{r['route_name']}: restriction data coverage is UNKNOWN."
                )

        reason = (
            "No suitable route found. All candidate routes are INELIGIBLE: "
            + " | ".join(summary_parts)
            + ". Modify your truck profile (height/weight/dimensions), delay departure, or choose a different destination."
        )
        return {
            "recommended_route_id": None,
            "route_name": None,
            "recommendation_status": "NO_SUITABLE_ROUTE",
            "no_suitable_route": True,
            "confidence": "LOW",
            "data_coverage": sorted_pairs[0][1]["data_coverage"]["status"],
            "ranking_score": None,
            "reason": reason,
            "selection_reasons": [],
            "rejected_routes": rejected_routes,
            "ranked_routes": ranked_routes,
            "warnings": all_warnings,
            "unknown_info": unknown_info,
            "ranking_criteria": RANKING_CRITERIA,
        }

    best_route, best_ra = eligible_pairs[0]
    best_cov = best_ra["data_coverage"]["status"]
    best_rest_cov = best_ra["data_coverage"]["restrictions_coverage"]
    best_truck = best_ra["truck_compatibility"]["status"]
    best_weather = best_ra["weather_risk"]["level"]

    if best_truck == "COMPATIBLE" and best_cov == "COMPLETE":
        confidence = "HIGH"
        rec_status = "RECOMMENDED"
    elif best_truck in ("COMPATIBLE", "WARNING") and best_rest_cov != "UNKNOWN":
        confidence = "MEDIUM"
        rec_status = "RECOMMENDED_WITH_CAUTION" if best_truck == "WARNING" else "RECOMMENDED"
    else:
        confidence = "LOW"
        rec_status = "RECOMMENDED_WITH_CAUTION"

    selection_reasons = [
        f"Overall risk {best_ra['overall_risk_level']} (weather {best_weather}, road hazards {best_ra['road_hazard_risk']['level']}).",
        f"Truck compatibility: {best_truck} (0 confirmed violations).",
        f"Distance {best_route.get('distance_km', 0)} km, estimated duration {best_route.get('duration_formatted', '')}.",
    ]
    unknown_info: list[str] = []
    if best_rest_cov == "UNKNOWN":
        unknown_info.append(
            f"{best_route['route_name']}: OpenStreetMap restriction coverage is UNKNOWN; route is not truck-certified."
        )
    elif best_cov == "PARTIAL":
        unknown_info.append(
            f"{best_route['route_name']}: restriction data coverage is PARTIAL; untagged bridges/roads remain unverified."
        )

    rejected_routes = []
    for r, ra in sorted_pairs:
        if r["route_id"] == best_route["route_id"]:
            continue
        if ra["eligibility"] == "INELIGIBLE":
            rej_reasons = ra.get("reasons") or ["Confirmed safety or truck restriction incompatibility."]
        else:
            rej_reasons = [
                f"Ranked below {best_route['route_name']} (overall {ra['overall_risk_level']}, "
                f"weather {ra['weather_risk']['level']}, truck {ra['truck_compatibility']['status']}, "
                f"score {ra['risk_score']}, duration {r.get('duration_formatted', '')})."
            ]
        rejected_routes.append(
            {
                "route_id": r["route_id"],
                "route_name": r["route_name"],
                "eligibility": ra["eligibility"],
                "overall_risk_level": ra["overall_risk_level"],
                "reasons": rej_reasons,
            }
        )

    caution_note = f" {unknown_info[0]}" if unknown_info else ""
    reason = (
        f"Recommended {best_route['route_name']} ({best_ra['overall_risk_level']} overall risk, "
        f"weather {best_weather}, truck {best_truck}, confidence {confidence}).{caution_note}"
    )

    return {
        "recommended_route_id": best_route["route_id"],
        "route_name": best_route["route_name"],
        "recommendation_status": rec_status,
        "no_suitable_route": False,
        "confidence": confidence,
        "data_coverage": best_cov,
        "ranking_score": best_ra["risk_score"],
        "reason": reason,
        "selection_reasons": selection_reasons,
        "rejected_routes": rejected_routes,
        "ranked_routes": ranked_routes,
        "warnings": best_ra.get("warnings") or [],
        "unknown_info": unknown_info,
        "ranking_criteria": RANKING_CRITERIA,
    }
