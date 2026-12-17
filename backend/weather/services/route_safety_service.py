"""Modular Route Safety Service combining weather, truck compatibility, and road hazards."""
from typing import Any

from restrictions.services.road_hazard_service import RoadHazardService
from restrictions.services.truck_compatibility_service import TruckCompatibilityService
from weather.services.risk_assessment_service import assess_route_risk


class RouteSafetyService:
    """Orchestrates combined route safety assessment across all data sources."""

    @staticmethod
    def assess_route(
        *,
        route: dict[str, Any],
        analyzed_route: dict[str, Any] | None,
        truck_profile: dict[str, Any] | None,
        raw_elements: list[dict[str, Any]],
        restriction_provider_ok: bool,
        restriction_provider_err: str | None,
        authority_hazards: list[dict[str, Any]] | None = None,
        authority_available: bool = True,
        weather_available: bool = True,
    ) -> tuple[dict[str, Any] | None, dict[str, Any], dict[str, Any]]:
        restriction_eval = None
        if truck_profile is not None:
            restriction_eval = TruckCompatibilityService.evaluate(
                route=route,
                truck_profile=truck_profile,
                raw_elements=raw_elements,
                provider_available=restriction_provider_ok,
                provider_error=restriction_provider_err,
            )

        hazard_eval = RoadHazardService.evaluate_route_hazards(
            route=route,
            raw_elements=raw_elements,
            provider_available=restriction_provider_ok,
            provider_error=restriction_provider_err,
            authority_hazards=authority_hazards,
            authority_available=authority_available,
        )

        assessment = assess_route_risk(
            analyzed_route=analyzed_route,
            restriction_eval=restriction_eval,
            hazard_eval=hazard_eval,
            weather_available=weather_available,
        )
        return restriction_eval, hazard_eval, assessment
