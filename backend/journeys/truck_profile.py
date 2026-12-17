"""Truck profile normalization and unit conversion helpers for Module 02 & Module 05."""
from typing import Any

LB_TO_KG = 0.45359237
KG_TO_LB = 1.0 / LB_TO_KG

VALID_TRUCK_TYPES = (
    "rigid_2_axle",
    "rigid_3_axle",
    "semi_trailer",
    "multi_axle_heavy",
    "tanker",
    "container",
    "custom",
)


def normalize_truck_profile(
    profile: dict[str, Any] | None,
    fallback_load_weight_lb: float | None = None,
) -> dict[str, Any]:
    """Normalize truck dimensions (metres) and weights (kilograms), including effective GVW."""
    if not profile or profile.get("height_m") is None:
        gvw_lb = float(
            fallback_load_weight_lb
            or (profile.get("effective_gvw_lb") if isinstance(profile, dict) else 0.0)
            or 0.0
        )
        gvw_kg = round(gvw_lb * LB_TO_KG, 2)
        return {
            "truck_type": "custom",
            "height_m": None,
            "width_m": None,
            "length_m": None,
            "tare_weight_kg": None,
            "payload_capacity_kg": None,
            "actual_payload_kg": None,
            "gross_weight_kg": gvw_kg if gvw_kg > 0 else None,
            "effective_gvw_kg": gvw_kg,
            "effective_gvw_lb": round(gvw_lb, 2),
            "axle_count": None,
            "max_axle_load_kg": None,
            "is_loaded": True,
            "dimensions_specified": False,
        }

    is_loaded = bool(profile.get("is_loaded", True))
    tare_kg = float(profile["tare_weight_kg"])
    capacity_kg = float(profile["payload_capacity_kg"])
    raw_payload_kg = float(profile.get("actual_payload_kg") or 0.0)
    effective_payload_kg = raw_payload_kg if is_loaded else 0.0

    explicit_gvw = profile.get("gross_weight_kg")
    if not is_loaded:
        effective_gvw_kg = tare_kg
    elif explicit_gvw is not None:
        effective_gvw_kg = float(explicit_gvw)
    else:
        effective_gvw_kg = tare_kg + effective_payload_kg

    effective_gvw_kg = round(effective_gvw_kg, 2)
    effective_gvw_lb = round(effective_gvw_kg * KG_TO_LB, 2)

    max_axle = profile.get("max_axle_load_kg")
    return {
        "truck_type": str(profile.get("truck_type") or "semi_trailer").strip(),
        "height_m": round(float(profile["height_m"]), 3),
        "width_m": round(float(profile["width_m"]), 3),
        "length_m": round(float(profile["length_m"]), 3),
        "tare_weight_kg": round(tare_kg, 2),
        "payload_capacity_kg": round(capacity_kg, 2),
        "actual_payload_kg": round(effective_payload_kg, 2),
        "gross_weight_kg": effective_gvw_kg,
        "effective_gvw_kg": effective_gvw_kg,
        "effective_gvw_lb": effective_gvw_lb,
        "axle_count": int(profile["axle_count"]),
        "max_axle_load_kg": round(float(max_axle), 2) if max_axle is not None else None,
        "is_loaded": is_loaded,
        "dimensions_specified": True,
    }
