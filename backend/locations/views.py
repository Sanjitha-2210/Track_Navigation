"""API views for location search powered by HERE Geocoding."""
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from locations.serializers import LocationSearchQuerySerializer
from locations.services import LocationServiceError, search_locations


@api_view(["GET"])
def location_search(request: Request) -> Response:
    """Search locations via HERE Geocoding API and return normalized results."""
    serializer = LocationSearchQuerySerializer(data=request.query_params)
    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": "Invalid location search query.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "fields": serializer.errors,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    query = serializer.validated_data["q"]
    limit = serializer.validated_data["limit"]

    try:
        results = search_locations(query=query, limit=limit)
    except LocationServiceError as exc:
        return Response(
            {
                "success": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "status": exc.http_status,
                },
            },
            status=exc.http_status,
        )

    return Response(
        {
            "success": True,
            "results": results,
        },
        status=status.HTTP_200_OK,
    )
