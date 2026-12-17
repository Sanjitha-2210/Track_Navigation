"""Persistent SQLite models for truck profiles and journeys."""
import uuid

from django.db import models


class TruckProfile(models.Model):
    """Normalized truck dimensions, weights, axle configuration, and load state."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, blank=True, default="")
    truck_type = models.CharField(max_length=40, default="semi_trailer")
    height_m = models.FloatField(null=True, blank=True)
    width_m = models.FloatField(null=True, blank=True)
    length_m = models.FloatField(null=True, blank=True)
    tare_weight_kg = models.FloatField(null=True, blank=True)
    payload_capacity_kg = models.FloatField(null=True, blank=True)
    actual_payload_kg = models.FloatField(null=True, blank=True)
    gross_weight_kg = models.FloatField(null=True, blank=True)
    effective_gvw_kg = models.FloatField()
    effective_gvw_lb = models.FloatField()
    axle_count = models.PositiveSmallIntegerField(null=True, blank=True)
    max_axle_load_kg = models.FloatField(null=True, blank=True)
    is_loaded = models.BooleanField(default=True)
    dimensions_specified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.truck_type} ({self.effective_gvw_kg} kg)"


class Journey(models.Model):
    """Validated truck journey with origin, destination, schedule, and truck profile."""

    journey_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    truck_profile = models.ForeignKey(
        TruckProfile,
        on_delete=models.PROTECT,
        related_name="journeys",
    )
    origin_id = models.CharField(max_length=255)
    origin_name = models.CharField(max_length=300)
    origin_latitude = models.FloatField()
    origin_longitude = models.FloatField()
    origin_data = models.JSONField(default=dict)

    destination_id = models.CharField(max_length=255)
    destination_name = models.CharField(max_length=300)
    destination_latitude = models.FloatField()
    destination_longitude = models.FloatField()
    destination_data = models.JSONField(default=dict)

    departure_datetime = models.DateTimeField()
    departure_timezone = models.CharField(max_length=100)
    load_weight_lb = models.FloatField()
    validation_status = models.CharField(max_length=20, default="valid")
    selected_route = models.ForeignKey(
        "routes.Route",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.origin_name} -> {self.destination_name} ({self.journey_id})"
