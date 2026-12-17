"""Modular Road Hazard Detection Service (OSM/Overpass + optional road authority feeds)."""
from datetime import datetime, timezone
import logging
from typing import Any

from django.conf import settings

from api.http_client import HttpClientError, RetryConfig, resilient_request
from restrictions.services.geometry_matcher_service import (
    extract_element_coordinates,
    point_to_polyline_distance_meters,
)
from restrictions.services.osm_restriction_provider import OSM_ATTRIBUTION

logger = logging.getLogger("restrictions.hazards")

POOR_SMOOTHNESS_VALUES = {"very_bad", "horrible", "very_horrible", "impassable"}
ADVISORY_SURFACES = {"unpaved", "gravel", "dirt", "mud", "sand", "ground", "earth"}


def _classify_osm_hazard(tags: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Classify OSM element tags into (hazard_type, severity, description) tuples."""
    detected: list[tuple[str, str, str]] = []
    highway = str(tags.get("highway") or "").strip().lower()
    access = str(tags.get("access") or "").strip().lower()
    hgv = str(tags.get("hgv") or "").strip().lower()
    construction = str(tags.get("construction") or "").strip().lower()
    ford = str(tags.get("ford") or "").strip().lower()
    flood_prone = str(tags.get("flood_prone") or "").strip().lower()
    hazard_tag = str(tags.get("hazard") or "").strip().lower()
    smoothness = str(tags.get("smoothness") or "").strip().lower()
    surface = str(tags.get("surface") or "").strip().lower()
    narrow = str(tags.get("narrow") or "").strip().lower()

    if highway == "construction" or construction:
        detected.append(
            (
                "CONSTRUCTION",
                "HIGH",
                f"Road construction zone ({construction or 'active work'}) reported on OSM.",
            )
        )
    if access in ("no", "private") or hgv == "no":
        detected.append(
            (
                "ROAD_CLOSURE",
                "CRITICAL",
                "Road closure or HGV access prohibition tagged on OSM.",
            )
        )
    if ford == "yes" or flood_prone == "yes" or "flood" in hazard_tag:
        detected.append(
            (
                "FLOODING",
                "HIGH",
                "Flood-prone crossing or ford tagged on OSM.",
            )
        )
    if "landslide" in hazard_tag or "rockfall" in hazard_tag or "falling_rocks" in hazard_tag:
        detected.append(
            (
                "LANDSLIDE",
                "HIGH",
                f"Landslide / rockfall hazard ({hazard_tag}) tagged on OSM.",
            )
        )
    elif "accident" in hazard_tag or "blackspot" in hazard_tag or "dangerous" in hazard_tag:
        detected.append(
            (
                "ACCIDENT_PRONE",
                "HIGH",
                f"Accident-prone location ({hazard_tag}) tagged on OSM.",
            )
        )
    elif hazard_tag:
        detected.append(
            (
                "HAZARD",
                "HIGH",
                f"Road hazard ({hazard_tag}) tagged on OSM.",
            )
        )

    if smoothness in POOR_SMOOTHNESS_VALUES:
        detected.append(
            (
                "POTHOLES_POOR_SURFACE",
                "MEDIUM",
                f"Severe road surface degradation / potholes (smoothness={smoothness}).",
            )
        )
    elif surface in ADVISORY_SURFACES:
        detected.append(
            (
                "POTHOLES_POOR_SURFACE",
                "MEDIUM",
                f"Unpaved road surface ({surface}); reduced traction and pothole risk.",
            )
        )

    if narrow == "yes":
        detected.append(
            (
                "NARROW_ROAD",
                "MEDIUM",
                "Narrow road segment tagged on OSM.",
            )
        )

    return detected


def fetch_authority_hazards() -> tuple[list[dict[str, Any]], bool]:
    """Optionally fetch verified hazards from a configured road-authority/government JSON feed."""
    feed_url = str(getattr(settings, "HAZARD_FEED_URL", "") or "").strip()
    if not feed_url:
        return [], True

    try:
        resp, _ = resilient_request(
            "GET",
            feed_url,
            headers={"Accept": "application/json"},
            config=RetryConfig(
                connect_timeout=3.0,
                read_timeout=4.0,
                max_retries=1,
                total_budget_seconds=6.0,
            ),
        )
        payload = resp.json()
        items = payload if isinstance(payload, list) else (payload.get("hazards") or payload.get("features") or [])
        return items if isinstance(items, list) else [], True
    except (HttpClientError, ValueError, TypeError) as exc:
        logger.warning("authority_hazard_feed_unavailable url=%s err=%s", feed_url, exc)
        return [], False


class RoadHazardService:
    """Evaluates real road hazards along a route geometry with deduplication and provenance."""

    @staticmethod
    def evaluate_route_hazards(
        *,
        route: dict[str, Any],
        raw_elements: list[dict[str, Any]],
        provider_available: bool = True,
        provider_error: str | None = None,
        authority_hazards: list[dict[str, Any]] | None = None,
        authority_available: bool = True,
        tolerance_meters: float = 150.0,
    ) -> dict[str, Any]:
        coordinates = (route.get("geometry") or {}).get("coordinates") or []
        now_iso = datetime.now(timezone.utc).isoformat()

        if not provider_available:
            return {
                "route_id": route.get("route_id", ""),
                "status": "DATA_UNAVAILABLE",
                "level": "UNKNOWN",
                "hazard_count": 0,
                "unique_hazard_count": 0,
                "hazards": [],
                "sources": ["osm_overpass"],
                "last_updated": now_iso,
                "available": False,
                "notice": provider_error
                or "Road hazard provider was unavailable; hazards are DATA_UNAVAILABLE.",
            }

        if len(coordinates) < 2:
            return {
                "route_id": route.get("route_id", ""),
                "status": "UNKNOWN",
                "level": "UNKNOWN",
                "hazard_count": 0,
                "unique_hazard_count": 0,
                "hazards": [],
                "sources": ["osm_overpass"],
                "last_updated": now_iso,
                "available": False,
                "notice": "Route geometry is insufficient to match road hazards.",
            }

        unique_hazards: dict[tuple[str, str, str], dict[str, Any]] = {}
        latest_ts = now_iso

        # 1. Process OSM/Overpass elements
        for elem in raw_elements:
            if not isinstance(elem, dict):
                continue
            coords = extract_element_coordinates(elem)
            if coords is None:
                continue
            lat, lng = coords
            dist_m = point_to_polyline_distance_meters(lat, lng, coordinates)
            if dist_m > tolerance_meters:
                continue

            tags = elem.get("tags") if isinstance(elem.get("tags"), dict) else {}
            osm_type = str(elem.get("type") or "way")
            osm_id = str(elem.get("id") or "")
            elem_ts = str(elem.get("_retrieved_at") or now_iso)
            latest_ts = elem_ts
            road_name = str(tags.get("name") or tags.get("ref") or "Unnamed road segment").strip()

            for h_type, severity, desc in _classify_osm_hazard(tags):
                dedup_key = ("osm_overpass", f"{osm_type}/{osm_id}", h_type)
                if dedup_key in unique_hazards:
                    continue
                unique_hazards[dedup_key] = {
                    "hazard_id": f"osm:{osm_type}/{osm_id}:{h_type}",
                    "type": h_type,
                    "restriction_type": h_type,
                    "latitude": round(lat, 6),
                    "longitude": round(lng, 6),
                    "severity": severity,
                    "source": "osm_overpass",
                    "attribution": OSM_ATTRIBUTION,
                    "verification_status": "VERIFIED",
                    "last_updated": elem_ts,
                    "distance_from_route_m": dist_m,
                    "road_name": road_name,
                    "description": desc,
                    "message": desc,
                }

        # 2. Process optional official road authority feed hazards
        sources = ["osm_overpass"]
        if authority_hazards:
            sources.append("road_authority_feed")
            for item in authority_hazards:
                if not isinstance(item, dict):
                    continue
                try:
                    lat = float(item.get("latitude") or item.get("lat"))
                    lng = float(item.get("longitude") or item.get("lng") or item.get("lon"))
                except (TypeError, ValueError):
                    continue
                dist_m = point_to_polyline_distance_meters(lat, lng, coordinates)
                if dist_m > tolerance_meters:
                    continue
                h_id = str(item.get("id") or item.get("hazard_id") or f"{lat:.4f},{lng:.4f}")
                h_type = str(item.get("type") or "HAZARD").upper()
                dedup_key = ("road_authority_feed", h_id, h_type)
                if dedup_key in unique_hazards:
                    continue
                unique_hazards[dedup_key] = {
                    "hazard_id": h_id,
                    "type": h_type,
                    "restriction_type": h_type,
                    "latitude": round(lat, 6),
                    "longitude": round(lng, 6),
                    "severity": str(item.get("severity") or "HIGH").upper(),
                    "source": str(item.get("source") or "road_authority_feed"),
                    "attribution": str(item.get("attribution") or "Road Authority Feed"),
                    "verification_status": "VERIFIED",
                    "last_updated": str(item.get("last_updated") or now_iso),
                    "distance_from_route_m": dist_m,
                    "road_name": str(item.get("road_name") or "Road segment"),
                    "description": str(item.get("description") or item.get("message") or h_type),
                    "message": str(item.get("description") or item.get("message") or h_type),
                }

        hazards_list = list(unique_hazards.values())
        count = len(hazards_list)

        if any(h["severity"] == "CRITICAL" for h in hazards_list):
            level = "CRITICAL"
        elif any(h["severity"] == "HIGH" for h in hazards_list):
            level = "HIGH"
        elif any(h["severity"] == "MEDIUM" for h in hazards_list):
            level = "MEDIUM"
        else:
            level = "LOW"

        verification_status = "PARTIALLY_VERIFIED" if not authority_available else "VERIFIED"
        notice = (
            f"Checked route corridor against OpenStreetMap hazard tags: {count} unique hazard(s) detected."
            if count > 0
            else "Checked route corridor against OpenStreetMap hazard tags: 0 mapped hazards detected."
        )

        return {
            "route_id": route.get("route_id", ""),
            "status": verification_status,
            "level": level,
            "hazard_count": count,
            "unique_hazard_count": count,
            "hazards": hazards_list,
            "sources": sources,
            "last_updated": latest_ts,
            "available": True,
            "notice": notice,
        }
