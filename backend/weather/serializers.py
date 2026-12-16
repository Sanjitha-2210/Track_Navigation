"""Serializers for Module 04 weather & risk analysis endpoint."""
from rest_framework import serializers


class WeatherAnalyzeRequestSerializer(serializers.Serializer):
    """Validates POST /api/v1/weather/analyze/ request payload."""

    journey_id = serializers.CharField(required=True, allow_blank=False, max_length=100)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)
    journey = serializers.DictField(required=False)
    routes = serializers.ListField(
        child=serializers.DictField(), required=False, allow_empty=False
    )
