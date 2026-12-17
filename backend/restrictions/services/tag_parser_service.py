"""OSM tag parsing and metric/imperial unit conversion for Module 05 restrictions."""
import math
import re
from typing import Any

NON_LIMIT_VALUES = {"none", "unsigned", "default", "no", "unknown", "unrestricted", ""}

_FEET_INCHES_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*(?:'|ft|feet)\s*(?:(\d+(?:\.\d+)?)\s*(?:\"|in|inches)?)?\s*$",
    re.IGNORECASE,
)
_METRIC_LEN_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*(m|meter|meters|metre|metres|cm)?\s*$",
    re.IGNORECASE,
)
_WEIGHT_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*(t|ton|tons|tonne|tonnes|mt|kg|kgs|lb|lbs|st)?\s*$",
    re.IGNORECASE,
)

BRIDGE_VALUES = {
    "yes",
    "viaduct",
    "aqueduct",
    "boardwalk",
    "cantilever",
    "covered",
    "low_water_crossing",
    "movable",
    "trestle",
}

ADVISORY_SURFACES = {"unpaved", "gravel", "dirt", "mud", "sand", "ground", "earth"}


def parse_length_meters(raw: Any) -> float | None:
    """Parse an OSM length/height/width tag into positive metres, or None if unknown/unparseable."""
    if raw is None or isinstance(raw, bool):
        return None
    text = str(raw).strip().lower()
    if text in NON_LIMIT_VALUES:
        return None

    m_metric = _METRIC_LEN_RE.match(text)
    if m_metric:
        val = float(m_metric.group(1))
        unit = (m_metric.group(2) or "m").lower()
        if not math.isfinite(val) or val <= 0:
            return None
        if unit == "cm":
            return round(val / 100.0, 3)
        return round(val, 3)

    m_imp = _FEET_INCHES_RE.match(text)
    if m_imp:
        feet = float(m_imp.group(1))
        inches = float(m_imp.group(2) or 0.0)
        total_m = (feet * 0.3048) + (inches * 0.0254)
        if not math.isfinite(total_m) or total_m <= 0:
            return None
        return round(total_m, 3)

    return None


def parse_weight_kg(raw: Any) -> float | None:
    """Parse an OSM maxweight/maxaxleload tag into positive kilograms, or None if unknown."""
    if raw is None or isinstance(raw, bool):
        return None
    text = str(raw).strip().lower()
    if text in NON_LIMIT_VALUES:
        return None

    m = _WEIGHT_RE.match(text)
    if not m:
        return None

    val = float(m.group(1))
    unit = (m.group(2) or "t").lower()
    if not math.isfinite(val) or val <= 0:
        return None

    if unit in ("t", "ton", "tons", "tonne", "tonnes", "mt"):
        kg = val * 1000.0
    elif unit in ("kg", "kgs"):
        kg = val
    elif unit in ("lb", "lbs"):
        kg = val * 0.45359237
    elif unit == "st":
        kg = val * 907.18474
    else:
        return None

    return round(kg, 2)


def parse_osm_tags(tags: dict[str, Any] | None) -> dict[str, Any]:
    """Extract normalized restriction limits and metadata from raw OSM element tags."""
    raw_tags = tags if isinstance(tags, dict) else {}
    unparseable_tags: list[str] = []

    def _parse_len_field(key: str) -> float | None:
        if key not in raw_tags or raw_tags[key] is None:
            return None
        parsed = parse_length_meters(raw_tags[key])
        if parsed is None and str(raw_tags[key]).strip().lower() not in NON_LIMIT_VALUES:
            unparseable_tags.append(f"{key}={raw_tags[key]}")
        return parsed

    def _parse_wt_field(key: str) -> float | None:
        if key not in raw_tags or raw_tags[key] is None:
            return None
        parsed = parse_weight_kg(raw_tags[key])
        if parsed is None and str(raw_tags[key]).strip().lower() not in NON_LIMIT_VALUES:
            unparseable_tags.append(f"{key}={raw_tags[key]}")
        return parsed

    maxheight_m = _parse_len_field("maxheight")
    maxheight_physical_m = _parse_len_field("maxheight:physical")
    height_candidates = [v for v in (maxheight_m, maxheight_physical_m) if v is not None]
    effective_height_m = min(height_candidates) if height_candidates else None

    maxwidth_m = _parse_len_field("maxwidth")
    maxlength_m = _parse_len_field("maxlength")
    maxweight_kg = _parse_wt_field("maxweight")
    maxaxleload_kg = _parse_wt_field("maxaxleload")

    hgv_access = str(raw_tags.get("hgv") or "").strip().lower() or None
    access = str(raw_tags.get("access") or "").strip().lower() or None
    motor_vehicle = str(raw_tags.get("motor_vehicle") or "").strip().lower() or None
    bridge_val = str(raw_tags.get("bridge") or "").strip().lower()
    is_bridge = bridge_val in BRIDGE_VALUES
    tunnel_val = str(raw_tags.get("tunnel") or "").strip().lower()
    is_tunnel = bool(tunnel_val and tunnel_val != "no")
    is_narrow = str(raw_tags.get("narrow") or "").strip().lower() == "yes"
    surface = str(raw_tags.get("surface") or "").strip().lower() or None
    hazard = str(raw_tags.get("hazard") or "").strip() or None
    conditional_restrictions = {
        k: str(raw_tags[k]).strip()
        for k in ("maxheight:conditional", "maxweight:conditional", "hgv:conditional")
        if raw_tags.get(k)
    }
    road_name = str(raw_tags.get("name") or raw_tags.get("ref") or "").strip()

    preserved_keys = (
        "name",
        "ref",
        "highway",
        "bridge",
        "tunnel",
        "maxheight",
        "maxheight:physical",
        "maxheight:conditional",
        "maxwidth",
        "maxlength",
        "maxweight",
        "maxweight:conditional",
        "maxaxleload",
        "hgv",
        "hgv:conditional",
        "access",
        "motor_vehicle",
        "narrow",
        "surface",
        "hazard",
    )
    preserved_tags = {k: raw_tags[k] for k in preserved_keys if k in raw_tags}

    return {
        "road_name": road_name,
        "maxheight_m": maxheight_m,
        "maxheight_physical_m": maxheight_physical_m,
        "effective_height_limit_m": effective_height_m,
        "maxwidth_m": maxwidth_m,
        "maxlength_m": maxlength_m,
        "maxweight_kg": maxweight_kg,
        "maxaxleload_kg": maxaxleload_kg,
        "hgv_access": hgv_access,
        "access": access,
        "motor_vehicle": motor_vehicle,
        "is_bridge": is_bridge,
        "is_tunnel": is_tunnel,
        "is_narrow": is_narrow,
        "surface": surface if surface in ADVISORY_SURFACES else None,
        "hazard": hazard,
        "conditional_restrictions": conditional_restrictions,
        "unparseable_tags": unparseable_tags,
        "raw_tags": preserved_tags,
    }
