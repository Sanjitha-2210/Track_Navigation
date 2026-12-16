"""DRF serializers for Module 02 journey validation."""
from typing import Any

from rest_framework import serializers

from journeys.validators import (
    locations_are_distinct,
    validate_finite_number,
    validate_future_departure,
    validate_timezone_name,
)


class LocationPointSerializer(serializers.Serializer):
    """Validates a selected, structured origin or destination location."""

    id = serializers.CharField(required=True, allow_blank=False, max_length=255)
    name = serializers.CharField(required=True, allow_blank=False, max_length=300)
    address = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=500
    )
    city = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=120
    )
    state = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=120
    )
    country = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=120
    )
    latitude = serializers.FloatField(required=True, min_value=-90.0, max_value=90.0)
    longitude = serializers.FloatField(required=True, min_value=-180.0, max_value=180.0)

    def validate_latitude(self, value: float) -> float:
        return validate_finite_number(value, "latitude")

    def validate_longitude(self, value: float) -> float:
        return validate_finite_number(value, "longitude")


class JourneyValidateRequestSerializer(serializers.Serializer):
    """Validates POST /api/v1/journeys/validate/ payloads."""

    origin = LocationPointSerializer(required=True)
    destination = LocationPointSerializer(required=True)
    departure_datetime = serializers.DateTimeField(required=True)
    departure_timezone = serializers.CharField(
        required=True, allow_blank=False, max_length=100
    )
    load_weight_lb = serializers.FloatField(required=True)

    def validate_load_weight_lb(self, value: float) -> float:
        weight = validate_finite_number(value, "load_weight_lb")
        if weight <= 0:
            raise serializers.ValidationError(
                "Truck load weight must be greater than zero."
            )
        return weight

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        errors: dict[str, list[str]] = {}

        tz = None
        try:
            tz = validate_timezone_name(attrs["departure_timezone"])
        except ValueError as exc:
            errors["departure_timezone"] = [str(exc)]

        if tz is not None:
            try:
                attrs["departure_datetime"] = validate_future_departure(
                    attrs["departure_datetime"], tz
                )
            except ValueError as exc:
                errors["departure_datetime"] = [str(exc)]

        if not locations_are_distinct(attrs["origin"], attrs["destination"]):
            errors["destination"] = [
                "Destination must be different from origin."
            ]

        if errors:
            raise serializers.ValidationError(errors)

        return attrs
