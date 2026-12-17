"""DRF serializers for Module 03 route generation and selection."""
import uuid
from typing import Any

from rest_framework import serializers

from journeys.serializers import LocationPointSerializer
from journeys.validators import (
    locations_are_distinct,
    validate_finite_number,
    validate_timezone_name,
)


class RouteGenerateRequestSerializer(serializers.Serializer):
    """Validates confirmed Module 02 journey data for route generation."""

    journey_id = serializers.CharField(
        required=False, allow_blank=True, max_length=100
    )
    origin = LocationPointSerializer(required=True)
    destination = LocationPointSerializer(required=True)
    departure_datetime = serializers.DateTimeField(required=True)
    departure_timezone = serializers.CharField(
        required=True, allow_blank=False, max_length=100
    )
    load_weight_lb = serializers.FloatField(required=True)
    truck_profile = serializers.DictField(required=False, allow_null=True, default=None)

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

        departure_dt = attrs["departure_datetime"]
        if departure_dt.tzinfo is None or departure_dt.utcoffset() is None:
            errors["departure_datetime"] = [
                "Departure datetime must include an explicit timezone offset."
            ]
        elif tz is not None:
            attrs["departure_datetime"] = departure_dt.astimezone(tz)

        if not locations_are_distinct(attrs["origin"], attrs["destination"]):
            errors["destination"] = [
                "Destination must be different from origin."
            ]

        if errors:
            raise serializers.ValidationError(errors)

        if not (attrs.get("journey_id") or "").strip():
            attrs["journey_id"] = str(uuid.uuid4())
        else:
            attrs["journey_id"] = attrs["journey_id"].strip()

        return attrs


class RouteSelectRequestSerializer(serializers.Serializer):
    """Validates route selection confirmation payload."""

    journey_id = serializers.CharField(
        required=True, allow_blank=False, max_length=100
    )
    route_id = serializers.CharField(
        required=True, allow_blank=False, max_length=140
    )
