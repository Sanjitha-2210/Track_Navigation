"""Persistent SQLite model for candidate OSRM routes."""
from django.db import models


class Route(models.Model):
    """Candidate road route generated for a Journey."""

    route_id = models.CharField(primary_key=True, max_length=140)
    journey = models.ForeignKey(
        "journeys.Journey",
        on_delete=models.CASCADE,
        related_name="routes",
    )
    route_name = models.CharField(max_length=80)
    provider = models.CharField(max_length=40, default="osrm")
    routing_mode = models.CharField(max_length=40, default="standard_driving")
    restriction_verification_status = models.CharField(max_length=40, default="UNKNOWN")
    warnings = models.JSONField(default=list)
    distance_meters = models.FloatField()
    distance_km = models.FloatField()
    duration_seconds = models.FloatField()
    duration_minutes = models.FloatField()
    duration_formatted = models.CharField(max_length=40)
    estimated_arrival_datetime = models.DateTimeField()
    summary = models.TextField(blank=True, default="")
    geometry = models.JSONField(default=dict)
    steps = models.JSONField(default=list)
    delta_distance_km = models.FloatField(default=0.0)
    delta_duration_minutes = models.FloatField(default=0.0)
    preliminary_score = models.FloatField(default=0.0)
    badges = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["route_id"]

    def __str__(self) -> str:
        return f"{self.route_name} ({self.route_id})"
