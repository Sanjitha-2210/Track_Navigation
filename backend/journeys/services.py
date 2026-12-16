"""Business logic for building validated Module 02 journey payloads."""
import uuid
from typing import Any


def _format_weight(weight: float) -> int | float:
    return int(weight) if float(weight).is_integer() else round(float(weight), 2)


def _normalize_location(loc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": loc["id"].strip(),
        "name": loc["name"].strip(),
        "address": (loc.get("address") or "").strip(),
        "city": (loc.get("city") or "").strip(),
        "state": (loc.get("state") or "").strip(),
        "country": (loc.get("country") or "").strip(),
        "latitude": round(float(loc["latitude"]), 6),
        "longitude": round(float(loc["longitude"]), 6),
    }


def build_validated_journey(validated_data: dict[str, Any]) -> dict[str, Any]:
    """Construct the normalized journey confirmation payload with a UUID reference."""
    departure_dt = validated_data["departure_datetime"]

    return {
        "journey_id": str(uuid.uuid4()),
        "origin": _normalize_location(validated_data["origin"]),
        "destination": _normalize_location(validated_data["destination"]),
        "departure_datetime": departure_dt.isoformat(),
        "departure_timezone": validated_data["departure_timezone"].strip(),
        "load_weight_lb": _format_weight(validated_data["load_weight_lb"]),
        "validation_status": "valid",
    }
