"""Persistent SQLite model for truck road restriction findings."""
from django.db import models


class RestrictionFinding(models.Model):
    """Individual OSM/official road restriction evaluation finding on a route."""

    journey = models.ForeignKey(
        "journeys.Journey",
        on_delete=models.CASCADE,
        related_name="restriction_findings",
    )
    route = models.ForeignKey(
        "routes.Route",
        on_delete=models.CASCADE,
        related_name="restriction_findings",
    )
    source_id = models.CharField(max_length=120)
    source = models.CharField(max_length=40, default="osm_overpass")
    attribution = models.CharField(max_length=200, blank=True, default="")
    restriction_type = models.CharField(max_length=60)
    status = models.CharField(max_length=20)
    severity = models.CharField(max_length=20)
    road_name = models.CharField(max_length=255, blank=True, default="")
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    distance_from_route_m = models.FloatField(null=True, blank=True)
    truck_value = models.FloatField(null=True, blank=True)
    limit_value = models.FloatField(null=True, blank=True)
    unit = models.CharField(max_length=20, blank=True, default="")
    message = models.TextField()
    raw_tags = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["route", "source_id", "restriction_type"],
                name="uniq_restriction_finding_per_route",
            )
        ]

    def __str__(self) -> str:
        return f"{self.restriction_type} [{self.status}] on {self.route_id}"


class RoadHazardFinding(models.Model):
    """Persistent SQLite model for deduplicated road hazards detected along a route."""

    journey = models.ForeignKey(
        "journeys.Journey",
        on_delete=models.CASCADE,
        related_name="road_hazards",
    )
    route = models.ForeignKey(
        "routes.Route",
        on_delete=models.CASCADE,
        related_name="road_hazards",
    )
    hazard_id = models.CharField(max_length=140)
    hazard_type = models.CharField(max_length=60)
    latitude = models.FloatField()
    longitude = models.FloatField()
    severity = models.CharField(max_length=20)
    source = models.CharField(max_length=60, default="osm_overpass")
    verification_status = models.CharField(max_length=30, default="VERIFIED")
    last_updated = models.DateTimeField()
    distance_from_route_m = models.FloatField(null=True, blank=True)
    road_name = models.CharField(max_length=255, blank=True, default="")
    description = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["route", "hazard_id", "hazard_type"],
                name="uniq_road_hazard_per_route",
            )
        ]

    def __str__(self) -> str:
        return f"{self.hazard_type} [{self.severity}] on {self.route_id}"
