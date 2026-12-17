"""Evaluate matched OSM road restrictions against a normalized truck profile."""
from datetime import datetime, timezone
from typing import Any

from restrictions.services.geometry_matcher_service import match_restrictions_to_route
from restrictions.services.osm_restriction_provider import OSM_ATTRIBUTION
from restrictions.services.tag_parser_service import parse_osm_tags


def _make_finding(
    *,
    elem: dict[str, Any],
    parsed: dict[str, Any],
    restriction_type: str,
    status_val: str,
    severity: str,
    message: str,
    truck_value: Any = None,
    limit_value: Any = None,
    unit: str = "",
) -> dict[str, Any]:
    osm_type = str(elem.get("type") or "way")
    osm_id = elem.get("id")
    return {
        "source_id": f"{osm_type}/{osm_id}" if osm_id is not None else "unknown",
        "source": "osm_overpass",
        "attribution": OSM_ATTRIBUTION,
        "restriction_type": restriction_type,
        "status": status_val,
        "severity": severity,
        "road_name": parsed.get("road_name") or "Unnamed road segment",
        "latitude": elem.get("_matched_lat"),
        "longitude": elem.get("_matched_lng"),
        "distance_from_route_m": elem.get("_distance_from_route_m"),
        "truck_value": truck_value,
        "limit_value": limit_value,
        "unit": unit,
        "message": message,
        "raw_tags": parsed.get("raw_tags") or {},
    }


def evaluate_route_restrictions(
    *,
    route: dict[str, Any],
    truck_profile: dict[str, Any],
    raw_elements: list[dict[str, Any]],
    provider_available: bool = True,
    provider_error: str | None = None,
    tolerance_meters: float = 50.0,
) -> dict[str, Any]:
    """Compare truck dimensions, weight, axles, and HGV class against matched route restrictions."""
    if not provider_available:
        return {
            "route_id": route["route_id"],
            "route_name": route["route_name"],
            "status": "UNKNOWN",
            "verification_status": "DATA_UNAVAILABLE",
            "eligible_for_truck": True,
            "data_coverage": "UNKNOWN",
            "coverage_notice": provider_error
            or "Road restriction data could not be retrieved; route compatibility is DATA_UNAVAILABLE.",
            "attribution": OSM_ATTRIBUTION,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "violation_count": 0,
            "warning_count": 0,
            "compatible_count": 0,
            "unknown_count": 1,
            "findings": [],
        }

    coordinates = (route.get("geometry") or {}).get("coordinates") or []
    matched = match_restrictions_to_route(
        raw_elements, coordinates, tolerance_meters=tolerance_meters
    )

    findings: list[dict[str, Any]] = []
    checked_limit_count = 0
    unknown_count = 0

    height_m = truck_profile.get("height_m")
    width_m = truck_profile.get("width_m")
    length_m = truck_profile.get("length_m")
    gvw_kg = truck_profile.get("effective_gvw_kg")
    max_axle_kg = truck_profile.get("max_axle_load_kg")

    for elem in matched:
        parsed = parse_osm_tags(elem.get("tags"))
        if parsed["unparseable_tags"]:
            unknown_count += 1
            findings.append(
                _make_finding(
                    elem=elem,
                    parsed=parsed,
                    restriction_type="UNPARSEABLE_TAG",
                    status_val="UNKNOWN",
                    severity="UNKNOWN",
                    message=f"Unparseable restriction tag(s): {', '.join(parsed['unparseable_tags'])}.",
                )
            )

        # 1. Height / Low-clearance bridge
        h_limit = parsed["effective_height_limit_m"]
        if h_limit is not None:
            r_type = "LOW_CLEARANCE_BRIDGE" if parsed["is_bridge"] else "MAX_HEIGHT"
            if height_m is None:
                unknown_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type=r_type,
                        status_val="UNKNOWN",
                        severity="UNKNOWN",
                        limit_value=h_limit,
                        unit="m",
                        message=f"Height limit {h_limit} m present, but truck height was not specified.",
                    )
                )
            elif height_m > h_limit:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type=r_type,
                        status_val="VIOLATION",
                        severity="CRITICAL",
                        truck_value=height_m,
                        limit_value=h_limit,
                        unit="m",
                        message=f"Truck height ({height_m} m) exceeds clearance limit ({h_limit} m).",
                    )
                )
            else:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type=r_type,
                        status_val="COMPATIBLE",
                        severity="NONE",
                        truck_value=height_m,
                        limit_value=h_limit,
                        unit="m",
                        message=f"Truck height ({height_m} m) fits clearance limit ({h_limit} m).",
                    )
                )

        # 2. Gross vehicle weight
        w_limit_kg = parsed["maxweight_kg"]
        if w_limit_kg is not None:
            if gvw_kg is None or gvw_kg <= 0:
                unknown_count += 1
            elif gvw_kg > w_limit_kg:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type="MAX_WEIGHT",
                        status_val="VIOLATION",
                        severity="CRITICAL",
                        truck_value=round(gvw_kg / 1000.0, 2),
                        limit_value=round(w_limit_kg / 1000.0, 2),
                        unit="t",
                        message=(
                            f"Truck GVW ({round(gvw_kg / 1000.0, 2)} t) exceeds "
                            f"road weight limit ({round(w_limit_kg / 1000.0, 2)} t)."
                        ),
                    )
                )
            else:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type="MAX_WEIGHT",
                        status_val="COMPATIBLE",
                        severity="NONE",
                        truck_value=round(gvw_kg / 1000.0, 2),
                        limit_value=round(w_limit_kg / 1000.0, 2),
                        unit="t",
                        message=(
                            f"Truck GVW ({round(gvw_kg / 1000.0, 2)} t) is within "
                            f"weight limit ({round(w_limit_kg / 1000.0, 2)} t)."
                        ),
                    )
                )

        # 3. Width
        wd_limit = parsed["maxwidth_m"]
        if wd_limit is not None:
            if width_m is None:
                unknown_count += 1
            elif width_m > wd_limit:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type="MAX_WIDTH",
                        status_val="VIOLATION",
                        severity="CRITICAL",
                        truck_value=width_m,
                        limit_value=wd_limit,
                        unit="m",
                        message=f"Truck width ({width_m} m) exceeds width limit ({wd_limit} m).",
                    )
                )
            else:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type="MAX_WIDTH",
                        status_val="COMPATIBLE",
                        severity="NONE",
                        truck_value=width_m,
                        limit_value=wd_limit,
                        unit="m",
                        message=f"Truck width ({width_m} m) fits width limit ({wd_limit} m).",
                    )
                )

        # 4. Length
        len_limit = parsed["maxlength_m"]
        if len_limit is not None:
            if length_m is None:
                unknown_count += 1
            elif length_m > len_limit:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type="MAX_LENGTH",
                        status_val="VIOLATION",
                        severity="CRITICAL",
                        truck_value=length_m,
                        limit_value=len_limit,
                        unit="m",
                        message=f"Truck length ({length_m} m) exceeds length limit ({len_limit} m).",
                    )
                )
            else:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type="MAX_LENGTH",
                        status_val="COMPATIBLE",
                        severity="NONE",
                        truck_value=length_m,
                        limit_value=len_limit,
                        unit="m",
                        message=f"Truck length ({length_m} m) fits length limit ({len_limit} m).",
                    )
                )

        # 5. Axle load (only when truck max_axle_load_kg is known)
        axle_limit = parsed["maxaxleload_kg"]
        if axle_limit is not None:
            if max_axle_kg is None:
                unknown_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type="AXLE_LOAD",
                        status_val="UNKNOWN",
                        severity="UNKNOWN",
                        limit_value=round(axle_limit / 1000.0, 2),
                        unit="t",
                        message=(
                            f"Axle load limit ({round(axle_limit / 1000.0, 2)} t) present, "
                            "but truck max axle load was not provided."
                        ),
                    )
                )
            elif max_axle_kg > axle_limit:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type="AXLE_LOAD",
                        status_val="VIOLATION",
                        severity="CRITICAL",
                        truck_value=round(max_axle_kg / 1000.0, 2),
                        limit_value=round(axle_limit / 1000.0, 2),
                        unit="t",
                        message=(
                            f"Truck axle load ({round(max_axle_kg / 1000.0, 2)} t) exceeds "
                            f"axle limit ({round(axle_limit / 1000.0, 2)} t)."
                        ),
                    )
                )
            else:
                checked_limit_count += 1
                findings.append(
                    _make_finding(
                        elem=elem,
                        parsed=parsed,
                        restriction_type="AXLE_LOAD",
                        status_val="COMPATIBLE",
                        severity="NONE",
                        truck_value=round(max_axle_kg / 1000.0, 2),
                        limit_value=round(axle_limit / 1000.0, 2),
                        unit="t",
                        message=(
                            f"Truck axle load ({round(max_axle_kg / 1000.0, 2)} t) fits "
                            f"axle limit ({round(axle_limit / 1000.0, 2)} t)."
                        ),
                    )
                )

        # 6. HGV / motor_vehicle / access
        if (
            parsed["hgv_access"] == "no"
            or parsed["access"] == "no"
            or parsed.get("motor_vehicle") == "no"
        ):
            checked_limit_count += 1
            findings.append(
                _make_finding(
                    elem=elem,
                    parsed=parsed,
                    restriction_type="HGV_PROHIBITED",
                    status_val="VIOLATION",
                    severity="CRITICAL",
                    message="Heavy goods vehicles (HGV) or motor vehicles are prohibited on this road segment.",
                )
            )
        elif parsed["hgv_access"] == "destination":
            findings.append(
                _make_finding(
                    elem=elem,
                    parsed=parsed,
                    restriction_type="HGV_DESTINATION_ONLY",
                    status_val="WARNING",
                    severity="HIGH",
                    message="Road segment is restricted to HGV local delivery/destination access only.",
                )
            )

        # Conditional restrictions (time/weight/weather-dependent)
        for cond_key, cond_val in (parsed.get("conditional_restrictions") or {}).items():
            findings.append(
                _make_finding(
                    elem=elem,
                    parsed=parsed,
                    restriction_type="CONDITIONAL_RESTRICTION",
                    status_val="WARNING",
                    severity="MODERATE",
                    message=f"Conditional restriction ({cond_key}={cond_val}); verify schedule/weight applicability.",
                )
            )

        # 7. Narrow road, hazard, unpaved surface warnings
        if parsed["is_narrow"]:
            findings.append(
                _make_finding(
                    elem=elem,
                    parsed=parsed,
                    restriction_type="NARROW_ROAD",
                    status_val="WARNING",
                    severity="MODERATE",
                    message="Narrow road segment reported; exercise caution for wide/long vehicles.",
                )
            )

        if parsed["hazard"]:
            findings.append(
                _make_finding(
                    elem=elem,
                    parsed=parsed,
                    restriction_type="HAZARD",
                    status_val="WARNING",
                    severity="HIGH",
                    message=f"Reported road hazard: {parsed['hazard']}.",
                )
            )

        if parsed["surface"]:
            findings.append(
                _make_finding(
                    elem=elem,
                    parsed=parsed,
                    restriction_type="UNPAVED_SURFACE",
                    status_val="WARNING",
                    severity="MODERATE",
                    message=f"Unpaved road surface ({parsed['surface']}); verify load suitability.",
                )
            )

    violation_count = sum(1 for f in findings if f["status"] == "VIOLATION")
    warning_count = sum(1 for f in findings if f["status"] == "WARNING")
    compatible_count = sum(1 for f in findings if f["status"] == "COMPATIBLE")

    if checked_limit_count == 0 or not truck_profile.get("dimensions_specified", False):
        data_coverage = "UNKNOWN"
        coverage_notice = (
            "OpenStreetMap has no tagged height/weight limits along this route corridor; "
            "missing restriction data is treated as UNKNOWN, not SAFE."
        )
    elif unknown_count > 0:
        data_coverage = "PARTIAL"
        coverage_notice = (
            "Some restriction tags were missing or unparseable; route verification is PARTIAL."
        )
    else:
        data_coverage = "PARTIAL"
        coverage_notice = (
            "Checked against available OpenStreetMap restriction tags; untagged bridges/roads "
            "remain unverified."
        )

    if violation_count > 0:
        overall_status = "VIOLATION"
        verification_status = "CONFIRMED_INCOMPATIBLE"
        eligible_for_truck = False
    elif warning_count > 0:
        overall_status = "WARNING"
        verification_status = "UNKNOWN" if data_coverage == "UNKNOWN" else "VERIFIED_COMPATIBLE"
        eligible_for_truck = True
    elif compatible_count > 0:
        overall_status = "COMPATIBLE"
        verification_status = "VERIFIED_COMPATIBLE"
        eligible_for_truck = True
    else:
        overall_status = "UNKNOWN"
        verification_status = "UNKNOWN"
        eligible_for_truck = True

    retrieved_at = next(
        (e.get("_retrieved_at") for e in raw_elements if isinstance(e, dict) and e.get("_retrieved_at")),
        datetime.now(timezone.utc).isoformat(),
    )

    return {
        "route_id": route["route_id"],
        "route_name": route["route_name"],
        "status": overall_status,
        "verification_status": verification_status,
        "eligible_for_truck": eligible_for_truck,
        "data_coverage": data_coverage,
        "coverage_notice": coverage_notice,
        "attribution": OSM_ATTRIBUTION,
        "retrieved_at": retrieved_at,
        "violation_count": violation_count,
        "warning_count": warning_count,
        "compatible_count": compatible_count,
        "unknown_count": unknown_count,
        "findings": findings,
    }
