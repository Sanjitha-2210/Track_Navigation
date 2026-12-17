"""Modular Road Restriction Service wrapping Overpass OSM restriction retrieval."""
from datetime import datetime, timezone
from typing import Any

from restrictions.services.osm_restriction_provider import (
    RestrictionServiceError,
    fetch_restrictions_for_routes,
)


class RoadRestrictionService:
    """Retrieves and caches OSM road restrictions for candidate routes."""

    @staticmethod
    def fetch_for_routes(
        routes: list[dict[str, Any]],
    ) -> dict[str, Any]:
        retrieved_at = datetime.now(timezone.utc).isoformat()
        try:
            elements = fetch_restrictions_for_routes(routes)
            return {
                "elements": elements,
                "provider_available": True,
                "provider_error": None,
                "source": "osm_overpass",
                "retrieved_at": retrieved_at,
            }
        except RestrictionServiceError as exc:
            return {
                "elements": [],
                "provider_available": False,
                "provider_error": exc.message,
                "source": "osm_overpass",
                "retrieved_at": retrieved_at,
            }
