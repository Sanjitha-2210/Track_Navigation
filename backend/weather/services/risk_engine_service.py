"""Assessment-compliant truck weather risk engine & priority route recommendation.

Exact Wind & Load Rules:
- Wind >= 55 mph: No Travel for all loads.
- Wind 45–54 mph and load > 30,000 lb: No Travel (otherwise Severe).
- Wind 35–44 mph and load > 40,000 lb: Severe (otherwise High).
- Wind 25–34 mph: Moderate.
- Wind < 25 mph: Low.

Rain (inches/hour):
- >= 1.0 in/hr: Severe
- 0.5–0.99 in/hr: High
- 0.2–0.49 in/hr: Moderate
- < 0.2 in/hr: Low

Snowfall (inches/hour):
- >= 2.0 in/hr: No Travel
- 1.0–1.99 in/hr: Severe
- 0.5–0.99 in/hr: High
- 0.1–0.49 in/hr: Moderate
- < 0.1 in/hr: Low
"""
from typing import Any

RISK_COLORS = {
    "Low": "#16A36A",
    "Moderate": "#F2A93B",
    "High": "#EA580C",
    "Severe": "#E24B4B",
    "No Travel": "#7F1D1D",
}

RISK_ORDER = {
    "Low": 0,
    "Moderate": 1,
    "High": 2,
    "Severe": 3,
    "No Travel": 4,
}


RISK_TO_ADVISORY = {
    "Low": "LOW",
    "Moderate": "MEDIUM",
    "High": "HIGH",
    "Severe": "HIGH",
    "No Travel": "CRITICAL",
}

FORECAST_DISCLAIMER = (
    "Weather forecast indicates potential atmospheric conditions only; it does not "
    "confirm flooding, road closures, or truck-specific road restrictions."
)


def classify_checkpoint_risk(
    weather: dict[str, Any], load_weight_lb: float
) -> dict[str, Any]:
    """Evaluate normalized wind (mph), rain (in/hr), snow (in/hr), and extended Open-Meteo factors."""
    wind_mph = float(weather.get("wind_speed_mph", 0.0))
    rain_in = float(weather.get("rain_in_hr", 0.0))
    snow_in = float(weather.get("snowfall_in_hr", 0.0))

    # Extended Open-Meteo factors for advisory context
    gust_kmh = float(weather.get("wind_gusts_kmh") or 0.0)
    precip_prob = weather.get("precipitation_probability")
    visibility_m = weather.get("visibility_m")
    temp_c = weather.get("temperature_c")
    cape = weather.get("cape")
    weather_code = int(weather.get("weather_code") or 0)

    reasons: list[str] = []
    advisory_factors: list[str] = []
    score = 10.0

    # Exact Wind + Load Weight Rules
    if wind_mph >= 55.0:
        score = max(score, 95.0)
        reasons.append(f"Wind {wind_mph} mph (>= 55 mph): No Travel for all loads")
    elif 45.0 <= wind_mph < 55.0:
        if load_weight_lb > 30000.0:
            score = max(score, 92.0)
            reasons.append(
                f"Wind {wind_mph} mph (45–54 mph) with load {int(load_weight_lb):,} lb (> 30,000 lb): No Travel"
            )
        else:
            score = max(score, 78.0)
            reasons.append(f"Severe wind ({wind_mph} mph)")
    elif 35.0 <= wind_mph < 45.0:
        if load_weight_lb > 40000.0:
            score = max(score, 75.0)
            reasons.append(
                f"Wind {wind_mph} mph (35–44 mph) with load {int(load_weight_lb):,} lb (> 40,000 lb): Severe"
            )
        else:
            score = max(score, 58.0)
            reasons.append(f"High wind ({wind_mph} mph)")
    elif wind_mph >= 25.0:
        score = max(score, 35.0)
        reasons.append(f"Moderate wind ({wind_mph} mph)")

    # Snowfall (inches/hour)
    if snow_in >= 2.0:
        score = max(score, 95.0)
        reasons.append(f"Extreme snowfall ({snow_in} in/hr): No Travel")
    elif snow_in >= 1.0:
        score = max(score, 76.0)
        reasons.append(f"Severe snowfall ({snow_in} in/hr)")
    elif snow_in >= 0.5:
        score = max(score, 56.0)
        reasons.append(f"High snowfall ({snow_in} in/hr)")
    elif snow_in >= 0.1:
        score = max(score, 32.0)
        reasons.append(f"Moderate snowfall ({snow_in} in/hr)")

    # Rainfall (inches/hour)
    if rain_in >= 1.0:
        score = max(score, 76.0)
        reasons.append(f"Severe rainfall ({rain_in} in/hr)")
    elif rain_in >= 0.5:
        score = max(score, 55.0)
        reasons.append(f"High rainfall ({rain_in} in/hr)")
    elif rain_in >= 0.2:
        score = max(score, 30.0)
        reasons.append(f"Moderate rainfall ({rain_in} in/hr)")

    # Extended Open-Meteo advisory checks (visibility, gusts, thunderstorms, precip prob, extreme temp)
    if gust_kmh >= 60.0:
        advisory_factors.append(f"Sudden wind gusts ({gust_kmh} km/h)")
    if precip_prob is not None and int(precip_prob) >= 70:
        advisory_factors.append(f"High precipitation probability ({int(precip_prob)}%)")
    if visibility_m is not None and float(visibility_m) < 1000.0:
        advisory_factors.append(f"Poor visibility ({int(visibility_m)} m)")
    if weather_code in (95, 96, 99) or (cape is not None and float(cape) >= 1000.0):
        advisory_factors.append("Thunderstorm / convective potential")
    if temp_c is not None and (float(temp_c) >= 42.0 or float(temp_c) <= 0.0):
        advisory_factors.append(f"Extreme temperature ({temp_c} °C)")

    if score >= 90:
        level = "No Travel"
    elif score >= 70:
        level = "Severe"
    elif score >= 50:
        level = "High"
    elif score >= 28:
        level = "Moderate"
    else:
        level = "Low"

    if not reasons:
        reasons.append("Clear conditions within safe thresholds")

    return {
        "risk_level": level,
        "advisory_level": RISK_TO_ADVISORY[level],
        "risk_score": round(score, 1),
        "color": RISK_COLORS[level],
        "reasons": reasons,
        "advisory_factors": advisory_factors,
        "disclaimer": FORECAST_DISCLAIMER,
    }


def analyze_route_weather_and_risk(
    route: dict[str, Any],
    checkpoints: list[dict[str, Any]],
    weather_list: list[dict[str, Any]],
    load_weight_lb: float,
) -> dict[str, Any]:
    """Attach weather + risk to checkpoints, build colored segments, and summarize route risk."""
    enriched_checkpoints: list[dict[str, Any]] = []
    for cp, weather in zip(checkpoints, weather_list):
        risk = classify_checkpoint_risk(weather, load_weight_lb)
        enriched_checkpoints.append(
            {
                **cp,
                "weather": weather,
                "risk": risk,
            }
        )

    coords = route["geometry"]["coordinates"]
    segments: list[dict[str, Any]] = []

    severe_miles = 0.0
    high_miles = 0.0
    no_travel_miles = 0.0

    for i in range(len(enriched_checkpoints) - 1):
        cp_start = enriched_checkpoints[i]
        cp_end = enriched_checkpoints[i + 1]
        seg_miles = round(max(0.0, cp_end["mile_marker"] - cp_start["mile_marker"]), 2)

        start_lvl = cp_start["risk"]["risk_level"]
        end_lvl = cp_end["risk"]["risk_level"]
        seg_level = (
            start_lvl
            if RISK_ORDER[start_lvl] >= RISK_ORDER[end_lvl]
            else end_lvl
        )

        if seg_level == "No Travel":
            no_travel_miles += seg_miles
        elif seg_level == "Severe":
            severe_miles += seg_miles
        elif seg_level == "High":
            high_miles += seg_miles

        start_pt = [cp_start["longitude"], cp_start["latitude"]]
        end_pt = [cp_end["longitude"], cp_end["latitude"]]
        intermediate = coords[cp_start["coord_index"] : cp_end["coord_index"]]
        seg_coords = [start_pt, *intermediate, end_pt]

        segments.append(
            {
                "segment_index": i,
                "risk_level": seg_level,
                "color": RISK_COLORS[seg_level],
                "miles": seg_miles,
                "geometry": {
                    "type": "LineString",
                    "coordinates": seg_coords,
                },
            }
        )

    scores = [cp["risk"]["risk_score"] for cp in enriched_checkpoints] or [10.0]
    avg_score = round(sum(scores) / len(scores), 1)
    max_level = max(
        (cp["risk"]["risk_level"] for cp in enriched_checkpoints),
        key=lambda lvl: RISK_ORDER[lvl],
        default="Low",
    )

    return {
        "route_id": route["route_id"],
        "route_name": route["route_name"],
        "distance_km": route["distance_km"],
        "duration_seconds": route["duration_seconds"],
        "duration_formatted": route["duration_formatted"],
        "estimated_arrival_datetime": route["estimated_arrival_datetime"],
        "checkpoints": enriched_checkpoints,
        "segments": segments,
        "risk_summary": {
            "overall_risk_level": max_level,
            "average_risk_score": avg_score,
            "severe_risk_miles": round(severe_miles, 2),
            "high_risk_miles": round(high_miles, 2),
            "no_travel_miles": round(no_travel_miles, 2),
            "eligible": no_travel_miles == 0.0,
        },
    }


def recommend_safest_route(analyzed_routes: list[dict[str, Any]]) -> dict[str, Any]:
    """Priority-based recommendation: eligible -> severe mi -> high mi -> avg risk -> duration."""
    if not analyzed_routes:
        return {
            "recommended_route_id": None,
            "route_name": None,
            "reason": "No routes available for recommendation.",
        }

    ranked = sorted(
        analyzed_routes,
        key=lambda r: (
            0 if r["risk_summary"]["eligible"] else 1,
            r["risk_summary"]["no_travel_miles"],
            r["risk_summary"]["severe_risk_miles"],
            r["risk_summary"]["high_risk_miles"],
            r["risk_summary"]["average_risk_score"],
            r["duration_seconds"],
        ),
    )
    best = ranked[0]
    rs = best["risk_summary"]

    if rs["eligible"]:
        reason = (
            f"Recommended as the safest eligible corridor ({rs['overall_risk_level']} peak risk, "
            f"avg score {rs['average_risk_score']}/100, {rs['severe_risk_miles']} severe mi, "
            f"{rs['high_risk_miles']} high-risk mi)."
        )
    else:
        reason = (
            f"All routes encounter No Travel conditions; {best['route_name']} has the fewest "
            f"No Travel miles ({rs['no_travel_miles']} mi). Delay departure if possible."
        )

    return {
        "recommended_route_id": best["route_id"],
        "route_name": best["route_name"],
        "reason": reason,
        "ranking_criteria": [
            "1. Route eligibility (0 No Travel miles)",
            "2. Lowest Severe-risk miles",
            "3. Lowest High-risk miles",
            "4. Lowest average risk score",
            "5. Shortest travel duration",
        ],
    }
