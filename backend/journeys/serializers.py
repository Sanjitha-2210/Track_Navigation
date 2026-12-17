"""DRF serializers for Module 02 journey validation."""
from typing import Any

from rest_framework import serializers

from journeys.truck_profile import VALID_TRUCK_TYPES, normalize_truck_profile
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


class TruckProfileSerializer(serializers.Serializer):
    """Validates complete truck dimensions, weights, axle config, and load state."""

    truck_type = serializers.ChoiceField(choices=VALID_TRUCK_TYPES, default="semi_trailer")
    height_m = serializers.FloatField(required=True)
    width_m = serializers.FloatField(required=True)
    length_m = serializers.FloatField(required=True)
    tare_weight_kg = serializers.FloatField(required=True)
    payload_capacity_kg = serializers.FloatField(required=True)
    actual_payload_kg = serializers.FloatField(required=False, default=0.0)
    gross_weight_kg = serializers.FloatField(required=False, allow_null=True, default=None)
    axle_count = serializers.IntegerField(required=True, min_value=2, max_value=12)
    max_axle_load_kg = serializers.FloatField(required=False, allow_null=True, default=None)
    is_loaded = serializers.BooleanField(required=False, default=True)

    def validate_height_m(self, value: float) -> float:
        v = validate_finite_number(value, "height_m")
        if not (1.0 <= v <= 6.5):
            raise serializers.ValidationError("Truck height must be between 1.0 m and 6.5 m.")
        return v

    def validate_width_m(self, value: float) -> float:
        v = validate_finite_number(value, "width_m")
        if not (1.0 <= v <= 4.5):
            raise serializers.ValidationError("Truck width must be between 1.0 m and 4.5 m.")
        return v

    def validate_length_m(self, value: float) -> float:
        v = validate_finite_number(value, "length_m")
        if not (2.0 <= v <= 30.0):
            raise serializers.ValidationError("Truck length must be between 2.0 m and 30.0 m.")
        return v

    def validate_tare_weight_kg(self, value: float) -> float:
        v = validate_finite_number(value, "tare_weight_kg")
        if v <= 0:
            raise serializers.ValidationError("Tare weight must be greater than zero.")
        return v

    def validate_payload_capacity_kg(self, value: float) -> float:
        v = validate_finite_number(value, "payload_capacity_kg")
        if v < 0:
            raise serializers.ValidationError("Payload capacity cannot be negative.")
        return v

    def validate_actual_payload_kg(self, value: float) -> float:
        v = validate_finite_number(value, "actual_payload_kg")
        if v < 0:
            raise serializers.ValidationError("Actual payload cannot be negative.")
        return v

    def validate_gross_weight_kg(self, value: float | None) -> float | None:
        if value is None:
            return None
        v = validate_finite_number(value, "gross_weight_kg")
        if v <= 0:
            raise serializers.ValidationError("Gross vehicle weight must be greater than zero.")
        return v

    def validate_max_axle_load_kg(self, value: float | None) -> float | None:
        if value is None:
            return None
        v = validate_finite_number(value, "max_axle_load_kg")
        if v <= 0:
            raise serializers.ValidationError("Max axle load must be greater than zero.")
        return v

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        tare = attrs["tare_weight_kg"]
        capacity = attrs["payload_capacity_kg"]
        actual_payload = attrs.get("actual_payload_kg", 0.0)
        is_loaded = attrs.get("is_loaded", True)
        explicit_gvw = attrs.get("gross_weight_kg")
        max_axle = attrs.get("max_axle_load_kg")

        if not is_loaded and actual_payload > 0:
            raise serializers.ValidationError(
                {"actual_payload_kg": ["Actual payload must be 0 when truck is unloaded."]}
            )

        if is_loaded and capacity > 0 and actual_payload > capacity:
            raise serializers.ValidationError(
                {"actual_payload_kg": ["Actual payload cannot exceed payload capacity."]}
            )

        calculated_gvw = tare if not is_loaded else (tare + actual_payload)
        if explicit_gvw is not None:
            if explicit_gvw < tare:
                raise serializers.ValidationError(
                    {"gross_weight_kg": ["Gross vehicle weight cannot be less than tare weight."]}
                )
            if not is_loaded and abs(explicit_gvw - tare) > 1.0:
                raise serializers.ValidationError(
                    {"gross_weight_kg": ["Unloaded gross vehicle weight must equal tare weight."]}
                )
            if is_loaded and abs(explicit_gvw - calculated_gvw) > max(500.0, calculated_gvw * 0.05):
                raise serializers.ValidationError(
                    {
                        "gross_weight_kg": [
                            "Gross vehicle weight contradicts tare weight plus actual payload."
                        ]
                    }
                )
            effective_gvw = explicit_gvw
        else:
            effective_gvw = calculated_gvw

        if max_axle is not None and max_axle > effective_gvw:
            raise serializers.ValidationError(
                {"max_axle_load_kg": ["Max axle load cannot exceed gross vehicle weight."]}
            )

        return attrs


class JourneyValidateRequestSerializer(serializers.Serializer):
    """Validates POST /api/v1/journeys/validate/ payloads."""

    origin = LocationPointSerializer(required=True)
    destination = LocationPointSerializer(required=True)
    departure_datetime = serializers.DateTimeField(required=True)
    departure_timezone = serializers.CharField(
        required=True, allow_blank=False, max_length=100
    )
    load_weight_lb = serializers.FloatField(required=True, allow_null=True)
    truck_profile = TruckProfileSerializer(required=False, allow_null=True, default=None)

    def get_fields(self) -> dict[str, serializers.Field]:
        fields = super().get_fields()
        initial = getattr(self, "initial_data", None)
        if isinstance(initial, dict) and initial.get("truck_profile") is not None:
            fields["load_weight_lb"].required = False
        return fields

    def validate_load_weight_lb(self, value: float | None) -> float | None:
        if value is None:
            return None
        weight = validate_finite_number(value, "load_weight_lb")
        if weight <= 0:
            raise serializers.ValidationError(
                "Truck load weight must be greater than zero."
            )
        return weight

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        errors: dict[str, list[str]] = {}

        if attrs.get("load_weight_lb") is None and attrs.get("truck_profile") is None:
            errors["load_weight_lb"] = [
                "Either load_weight_lb or truck_profile must be provided."
            ]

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

        normalized_profile = normalize_truck_profile(
            attrs.get("truck_profile"),
            fallback_load_weight_lb=attrs.get("load_weight_lb"),
        )
        attrs["normalized_truck_profile"] = normalized_profile
        if attrs.get("load_weight_lb") is None:
            attrs["load_weight_lb"] = normalized_profile["effective_gvw_lb"]

        return attrs
