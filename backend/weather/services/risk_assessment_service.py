"""Module 06 — Centralized Advanced Risk Assessment Engine.

Combines:
1. Weather Risk (Module 04 Open-Meteo checkpoints & thresholds)
2. Truck Compatibility (Module 05 OSM/Overpass dimension, weight, axle, and HGV findings)
3. Road Hazard Risk (Module 05 narrow road, unpaved surface, bridge, and hazard findings)
4. Data Quality & Coverage (explicitly distinguishing COMPATIBLE from UNKNOWN)

Note: This service assesses each route independently and does NOT perform final route
ranking/recommendation (Module 07).
"""
from typing import Any

from restrictions.services.osm_restriction_provider import OSM_ATTRIBUTION
from weather.services.risk_engine_service import RISK_TO_ADVISORY

ADVISORY_ORDER = {
    "LOW": 0,
    "MEDIUM": 1,
    "HIGH": 2,
    "CRITICAL": 3,
}

HAZARD_TYPES = {
    "NARROW_ROAD",
    "UNPAVED_SURFACE",
    "HAZARD",
    "HGV_DESTINATION_ONLY",
    "LOW_CLEARANCE_BRIDGE",
}

HAZARD_BASE_SCORE = {
    "LOW": 10.0,
    "MEDIUM": 45.0,
    "HIGH": 70.0,
    "CRITICAL": 100.0,
    "UNKNOWN": 25.0,
}

OPEN_METEO_ATTRIBUTION = "Weather data by Open-Meteo.com (CC BY 4.0)"
NOT_CERTIFIED_NOTICE = (
    "Routes are generated via standard OSRM driving geometry and evaluated against "
    "available Open-Meteo and OpenStreetMap tags; routes are not truck-certified."
)


def _assess_weather_component(
    analyzed_route: dict[str, Any] | None,
    *,
    weather_available: bool,
) -> dict[str, Any]:
    if not weather_available or not analyzed_route:
        return {
            "level": "UNKNOWN",
            "score": None,
            "eligible": True,
            "reasons": ["Weather forecast data is unavailable for this route."],
            "advisory_factors": [],
            "available": False,
        }

    checkpoints = analyzed_route.get("checkpoints") or []
    rs = analyzed_route.get("risk_summary") or {}
    if not checkpoints or not rs:
        return {
            "level": "UNKNOWN",
            "score": None,
            "eligible": True,
            "reasons": ["No weather checkpoints were evaluated for this route."],
            "advisory_factors": [],
            "available": False,
        }

    peak = str(rs.get("overall_risk_level") or "Low")
    level = RISK_TO_ADVISORY.get(peak, "UNKNOWN")
    avg_score = float(rs.get("average_risk_score") or 10.0)
    weather_eligible = bool(rs.get("weather_eligible", rs.get("eligible", True)))

    reasons: list[str] = []
    advisory_factors: list[str] = []
    for cp in checkpoints:
        risk = cp.get("risk") or {}
        for r in risk.get("reasons") or []:
            if r not in reasons and r != "Clear conditions within safe thresholds":
                reasons.append(r)
        for af in risk.get("advisory_factors") or []:
            if af not in advisory_factors:
                advisory_factors.append(af)

    if not reasons:
        reasons.append("Forecasted rainfall, wind, and temperature are within safe thresholds.")

    return {
        "level": level,
        "score": round(avg_score, 1),
        "eligible": weather_eligible,
        "reasons": reasons[:6],
        "advisory_factors": advisory_factors[:6],
        "available": True,
    }


def _assess_road_hazards(
    restriction_eval: dict[str, Any] | None,
    hazard_eval: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if hazard_eval is not None:
        return {
            "level": hazard_eval.get("level", "UNKNOWN"),
            "status": hazard_eval.get("status", "UNKNOWN"),
            "hazard_count": int(hazard_eval.get("unique_hazard_count", hazard_eval.get("hazard_count", 0))),
            "unique_hazard_count": int(hazard_eval.get("unique_hazard_count", hazard_eval.get("hazard_count", 0))),
            "hazards": hazard_eval.get("hazards") or [],
            "sources": hazard_eval.get("sources") or ["osm_overpass"],
            "last_updated": hazard_eval.get("last_updated"),
            "notice": hazard_eval.get("notice") or "",
            "available": bool(hazard_eval.get("available", False)),
        }

    if not restriction_eval:
        return {
            "level": "UNKNOWN",
            "status": "UNKNOWN",
            "hazard_count": 0,
            "unique_hazard_count": 0,
            "hazards": [],
            "sources": ["osm_overpass"],
            "last_updated": None,
            "notice": "Road hazard data has not been evaluated; hazard status is UNKNOWN.",
            "available": False,
        }

    coverage = str(restriction_eval.get("data_coverage") or "UNKNOWN")
    verification_status = str(restriction_eval.get("verification_status") or "")
    findings = restriction_eval.get("findings") or []
    hazards = [f for f in findings if f.get("restriction_type") in HAZARD_TYPES]

    if verification_status == "DATA_UNAVAILABLE":
        return {
            "level": "UNKNOWN",
            "status": "DATA_UNAVAILABLE",
            "hazard_count": 0,
            "unique_hazard_count": 0,
            "hazards": [],
            "sources": ["osm_overpass"],
            "last_updated": restriction_eval.get("retrieved_at"),
            "notice": restriction_eval.get("coverage_notice") or "Road hazard provider unavailable.",
            "available": False,
        }

    if coverage == "UNKNOWN" and not hazards:
        return {
            "level": "UNKNOWN",
            "status": "UNKNOWN",
            "hazard_count": 0,
            "unique_hazard_count": 0,
            "hazards": [],
            "sources": ["osm_overpass"],
            "last_updated": restriction_eval.get("retrieved_at"),
            "notice": restriction_eval.get("coverage_notice") or "Road hazard coverage is UNKNOWN.",
            "available": False,
        }

    if any(h.get("status") == "VIOLATION" or h.get("severity") == "CRITICAL" for h in hazards):
        level = "CRITICAL"
    elif any(h.get("severity") == "HIGH" for h in hazards):
        level = "HIGH"
    elif any(h.get("severity") == "MODERATE" for h in hazards):
        level = "MEDIUM"
    else:
        level = "LOW"

    return {
        "level": level,
        "status": "VERIFIED" if coverage == "COMPLETE" else "PARTIALLY_VERIFIED",
        "hazard_count": len(hazards),
        "unique_hazard_count": len(hazards),
        "hazards": hazards,
        "sources": ["osm_overpass"],
        "last_updated": restriction_eval.get("retrieved_at"),
        "notice": "",
        "available": True,
    }


def assess_route_risk(
    *,
    analyzed_route: dict[str, Any] | None,
    restriction_eval: dict[str, Any] | None,
    hazard_eval: dict[str, Any] | None = None,
    weather_available: bool = True,
) -> dict[str, Any]:
    """Produce a unified Module 06 combined risk assessment for a single candidate route."""
    weather = _assess_weather_component(analyzed_route, weather_available=weather_available)
    hazards = _assess_road_hazards(restriction_eval, hazard_eval=hazard_eval)

    if restriction_eval:
        truck_status = str(restriction_eval.get("status") or "UNKNOWN")
        truck_verif = str(restriction_eval.get("verification_status") or "UNKNOWN")
        truck_eligible = bool(restriction_eval.get("eligible_for_truck", True))
        rest_coverage = str(restriction_eval.get("data_coverage") or "UNKNOWN")
        rest_notice = str(restriction_eval.get("coverage_notice") or "")
        truck_compat = {
            "status": truck_status,
            "verification_status": truck_verif,
            "eligible": truck_eligible,
            "verified_segments": int(restriction_eval.get("verified_segments", restriction_eval.get("compatible_count", 0))),
            "incompatible_segments": int(restriction_eval.get("incompatible_segments", restriction_eval.get("violation_count", 0))),
            "unknown_segments": int(restriction_eval.get("unknown_segments", restriction_eval.get("unknown_count", 0))),
            "total_segments": int(restriction_eval.get("total_segments", 0)),
            "violation_count": int(restriction_eval.get("violation_count", 0)),
            "warning_count": int(restriction_eval.get("warning_count", 0)),
            "compatible_count": int(restriction_eval.get("compatible_count", 0)),
            "unknown_count": int(restriction_eval.get("unknown_count", 0)),
        }
    else:
        truck_status = "UNKNOWN"
        truck_eligible = True
        rest_coverage = "UNKNOWN"
        rest_notice = "Road restriction data has not been evaluated; compatibility is UNKNOWN."
        truck_compat = {
            "status": "UNKNOWN",
            "verification_status": "UNKNOWN",
            "eligible": True,
            "verified_segments": 0,
            "incompatible_segments": 0,
            "unknown_segments": 0,
            "total_segments": 0,
            "violation_count": 0,
            "warning_count": 0,
            "compatible_count": 0,
            "unknown_count": 0,
        }

    # Eligibility: confirmed truck incompatibility OR weather No Travel => INELIGIBLE
    is_eligible = bool(weather["eligible"]) and truck_eligible
    eligibility = "ELIGIBLE" if is_eligible else "INELIGIBLE"

    # Overall risk level (numeric score NEVER overrides a confirmed violation)
    if not is_eligible:
        overall_risk_level = "CRITICAL"
    elif weather["level"] == "UNKNOWN":
        overall_risk_level = "UNKNOWN"
    else:
        candidates = [weather["level"]]
        if hazards["level"] in ADVISORY_ORDER:
            candidates.append(hazards["level"])
        overall_risk_level = max(candidates, key=lambda lvl: ADVISORY_ORDER[lvl])

    # Data coverage status
    if not weather["available"] and rest_coverage == "UNKNOWN":
        cov_status = "UNKNOWN"
    elif not weather["available"] or rest_coverage != "COMPLETE":
        cov_status = "PARTIAL"
    else:
        cov_status = "COMPLETE"

    # Documented combined risk score (0-100; None when overall risk is UNKNOWN)
    if overall_risk_level == "UNKNOWN":
        risk_score: float | None = None
    elif not is_eligible:
        risk_score = 100.0
    else:
        w_score = float(weather["score"] or 10.0)
        h_score = HAZARD_BASE_SCORE.get(hazards["level"], 25.0)
        risk_score = round(min(99.0, (0.7 * w_score) + (0.3 * h_score)), 1)

    reasons: list[str] = []
    warnings: list[str] = []

    if truck_status == "VIOLATION" and restriction_eval:
        for f in restriction_eval.get("findings") or []:
            if f.get("status") == "VIOLATION":
                reasons.append(f["message"])
    if not weather["eligible"]:
        reasons.extend(weather["reasons"])
    elif weather["available"]:
        reasons.extend(weather["reasons"])

    if restriction_eval:
        for f in restriction_eval.get("findings") or []:
            if f.get("status") == "WARNING":
                msg = f["message"]
                if msg not in warnings:
                    warnings.append(msg)
    for af in weather["advisory_factors"]:
        if af not in warnings:
            warnings.append(af)

    if rest_coverage == "UNKNOWN" and not rest_notice:
        warnings.append("Restriction data is UNKNOWN (untagged corridor).")

    return {
        "overall_risk_level": overall_risk_level,
        "eligibility": eligibility,
        "risk_score": risk_score,
        "scoring_method": "0.7 * weather_avg_score + 0.3 * road_hazard_score (overridden to 100 / CRITICAL when INELIGIBLE)",
        "weather_risk": {
            "level": weather["level"],
            "score": weather["score"],
            "reasons": weather["reasons"],
            "advisory_factors": weather["advisory_factors"],
        },
        "truck_compatibility": truck_compat,
        "road_hazard_risk": {
            "level": hazards["level"],
            "status": hazards["status"],
            "hazard_count": hazards["hazard_count"],
            "unique_hazard_count": hazards["unique_hazard_count"],
            "sources": hazards["sources"],
            "last_updated": hazards["last_updated"],
            "notice": hazards["notice"],
            "hazards": hazards["hazards"],
        },
        "data_coverage": {
            "status": cov_status,
            "weather_available": weather["available"],
            "restrictions_coverage": rest_coverage,
            "notice": rest_notice,
        },
        "reasons": reasons[:8],
        "warnings": warnings[:8],
        "truck_certified": False,
        "disclosure": NOT_CERTIFIED_NOTICE,
        "attribution": [OPEN_METEO_ATTRIBUTION, OSM_ATTRIBUTION],
    }
