"""DRF serializers for Module 05 truck restriction analysis."""
from rest_framework import serializers

from journeys.serializers import TruckProfileSerializer


class RestrictionAnalyzeRequestSerializer(serializers.Serializer):
    """Validates POST /api/v1/restrictions/analyze/ request payload."""

    journey_id = serializers.CharField(required=True, allow_blank=False, max_length=100)
    truck_profile = TruckProfileSerializer(required=False, allow_null=True, default=None)
    journey = serializers.DictField(required=False)
    routes = serializers.ListField(
        child=serializers.DictField(), required=False, allow_empty=False
    )
