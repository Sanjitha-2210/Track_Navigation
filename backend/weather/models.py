"""Persistent SQLite models for weather analyses, checkpoints, and final route recommendations."""
import uuid

from django.db import models


class WeatherAnalysis(models.Model):
    """Route-level weather & combined eligibility analysis for a specific interval."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    journey = models.ForeignKey(
        "journeys.Journey",
        on_delete=models.CASCADE,
        related_name="weather_analyses",
    )
    route = models.ForeignKey(
        "routes.Route",
        on_delete=models.CASCADE,
        related_name="weather_analyses",
    )
    interval_miles = models.PositiveSmallIntegerField(default=25)
    load_weight_lb = models.FloatField()
    weather_provider = models.CharField(max_length=40, default="open_meteo")
    attribution = models.CharField(max_length=200, blank=True, default="")
    overall_risk_level = models.CharField(max_length=30)
    average_risk_score = models.FloatField()
    severe_risk_miles = models.FloatField(default=0.0)
    high_risk_miles = models.FloatField(default=0.0)
    no_travel_miles = models.FloatField(default=0.0)
    weather_eligible = models.BooleanField(default=True)
    restriction_eligible = models.BooleanField(default=True)
    eligible = models.BooleanField(default=True)
    segments = models.JSONField(default=list)
    heatmap_hours = models.JSONField(default=list)
    combined_assessment = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["route", "interval_miles", "load_weight_lb"],
                name="uniq_weather_analysis_route_interval_weight",
            )
        ]

    def __str__(self) -> str:
        return f"{self.route_id} @ {self.interval_miles}mi ({self.overall_risk_level})"


class WeatherCheckpoint(models.Model):
    """Individual sampled checkpoint along a route with forecast and risk score."""

    analysis = models.ForeignKey(
        WeatherAnalysis,
        on_delete=models.CASCADE,
        related_name="checkpoints",
    )
    checkpoint_index = models.PositiveIntegerField()
    mile_marker = models.FloatField()
    latitude = models.FloatField()
    longitude = models.FloatField()
    eta_datetime = models.DateTimeField()
    temperature_c = models.FloatField(null=True, blank=True)
    temperature_f = models.FloatField(null=True, blank=True)
    wind_speed_mph = models.FloatField(default=0.0)
    wind_gusts_mph = models.FloatField(default=0.0)
    rain_in_hr = models.FloatField(default=0.0)
    snowfall_in_hr = models.FloatField(default=0.0)
    weather_code = models.IntegerField(default=0)
    risk_level = models.CharField(max_length=30)
    risk_score = models.FloatField()
    risk_reasons = models.JSONField(default=list)

    class Meta:
        ordering = ["checkpoint_index"]
        constraints = [
            models.UniqueConstraint(
                fields=["analysis", "checkpoint_index"],
                name="uniq_checkpoint_index_per_analysis",
            )
        ]


class RouteRecommendation(models.Model):
    """Final combined safety & truck-compatibility recommendation for a Journey."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    journey = models.ForeignKey(
        "journeys.Journey",
        on_delete=models.CASCADE,
        related_name="recommendations",
    )
    recommended_route = models.ForeignKey(
        "routes.Route",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="recommendations",
    )
    interval_miles = models.PositiveSmallIntegerField(default=25)
    no_suitable_route = models.BooleanField(default=False)
    reason = models.TextField()
    ranking_criteria = models.JSONField(default=list)
    restriction_status = models.CharField(max_length=30, default="UNKNOWN")
    data_coverage = models.CharField(max_length=30, default="UNKNOWN")
    recommendation_payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["journey", "interval_miles"],
                name="uniq_recommendation_journey_interval",
            )
        ]
