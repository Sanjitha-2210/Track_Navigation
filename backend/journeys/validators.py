"""Domain validators for journey planning requests."""
import math
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def validate_timezone_name(tz_name: str) -> ZoneInfo:
    """Validate an IANA timezone string and return a ZoneInfo instance."""
    cleaned = (tz_name or "").strip()
    if not cleaned:
        raise ValueError("Departure timezone is required.")
    try:
        return ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ValueError(f"Invalid IANA timezone: '{cleaned}'.") from exc


def validate_finite_number(value: Any, field_name: str) -> float:
    """Ensure a numeric value is finite (not NaN or Infinity)."""
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a valid number.")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc
    if not math.isfinite(num):
        raise ValueError(f"{field_name} must be a finite number.")
    return num


def validate_future_departure(
    departure_dt: datetime, tz: ZoneInfo, now_utc: datetime | None = None
) -> datetime:
    """Ensure departure datetime is timezone-aware and strictly in the future."""
    if departure_dt.tzinfo is None or departure_dt.utcoffset() is None:
        raise ValueError(
            "Departure datetime must include an explicit timezone offset."
        )

    localized = departure_dt.astimezone(tz)
    reference_now = now_utc or datetime.now(timezone.utc)
    if localized.astimezone(timezone.utc) <= reference_now:
        raise ValueError("Departure date and time must be in the future.")

    return localized


def locations_are_distinct(origin: dict[str, Any], destination: dict[str, Any]) -> bool:
    """Return True if origin and destination represent distinct locations."""
    origin_id = str(origin.get("id") or "").strip()
    dest_id = str(destination.get("id") or "").strip()
    if origin_id and dest_id and origin_id == dest_id:
        return False

    lat_diff = abs(float(origin["latitude"]) - float(destination["latitude"]))
    lng_diff = abs(float(origin["longitude"]) - float(destination["longitude"]))
    if lat_diff < 1e-4 and lng_diff < 1e-4:
        return False

    return True
