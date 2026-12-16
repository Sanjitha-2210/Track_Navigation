"""Serializers for validating location search query parameters."""
from rest_framework import serializers


class LocationSearchQuerySerializer(serializers.Serializer):
    """Validates query string parameters for GET /api/v1/locations/search/."""

    q = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        min_length=2,
        max_length=200,
        error_messages={
            "required": "Search query parameter 'q' is required.",
            "blank": "Search query cannot be empty.",
            "min_length": "Search query must be at least 2 characters.",
            "max_length": "Search query must not exceed 200 characters.",
        },
    )
    limit = serializers.IntegerField(
        required=False,
        default=6,
        min_value=1,
        max_value=10,
    )
