"""Modular Truck Compatibility Service with segment-level classification."""
from typing import Any

from restrictions.services.restriction_evaluator_service import evaluate_route_restrictions


class TruckCompatibilityService:
    """Evaluates truck compatibility at segment and route levels."""

    @staticmethod
    def evaluate(
        *,
        route: dict[str, Any],
        truck_profile: dict[str, Any],
        raw_elements: list[dict[str, Any]],
        provider_available: bool = True,
        provider_error: str | None = None,
        tolerance_meters: float = 50.0,
    ) -> dict[str, Any]:
        coordinates = (route.get("geometry") or {}).get("coordinates") or []
        steps = route.get("steps") or []
        total_segments = max(len(steps), 1)

        if not provider_available:
            eval_result = evaluate_route_restrictions(
                route=route,
                truck_profile=truck_profile,
                raw_elements=[],
                provider_available=False,
                provider_error=provider_error,
                tolerance_meters=tolerance_meters,
            )
            eval_result["verification_status"] = "DATA_UNAVAILABLE"
            eval_result["verified_segments"] = 0
            eval_result["incompatible_segments"] = 0
            eval_result["unknown_segments"] = total_segments
            eval_result["total_segments"] = total_segments
            return eval_result

        if len(coordinates) < 2:
            eval_result = evaluate_route_restrictions(
                route=route,
                truck_profile=truck_profile,
                raw_elements=[],
                provider_available=True,
                tolerance_meters=tolerance_meters,
            )
            eval_result["verification_status"] = "UNKNOWN"
            eval_result["coverage_notice"] = (
                "Route geometry cannot be matched to restriction data; compatibility is UNKNOWN."
            )
            eval_result["verified_segments"] = 0
            eval_result["incompatible_segments"] = 0
            eval_result["unknown_segments"] = total_segments
            eval_result["total_segments"] = total_segments
            return eval_result

        eval_result = evaluate_route_restrictions(
            route=route,
            truck_profile=truck_profile,
            raw_elements=raw_elements,
            provider_available=True,
            tolerance_meters=tolerance_meters,
        )

        compatible_count = int(eval_result.get("compatible_count", 0))
        violation_count = int(eval_result.get("violation_count", 0))
        unknown_count = int(eval_result.get("unknown_count", 0))

        # Segment-level breakdown: never treat untagged segments as verified compatible
        incompatible_segments = violation_count
        verified_segments = compatible_count
        unknown_segments = max(unknown_count, max(0, total_segments - verified_segments - incompatible_segments))

        eval_result["verified_segments"] = verified_segments
        eval_result["incompatible_segments"] = incompatible_segments
        eval_result["unknown_segments"] = unknown_segments
        eval_result["total_segments"] = max(total_segments, verified_segments + incompatible_segments + unknown_segments)
        return eval_result
