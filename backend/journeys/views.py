"""API views for Module 02 journey validation."""
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from journeys.serializers import JourneyValidateRequestSerializer
from journeys.services import build_validated_journey


@api_view(["POST"])
def validate_journey(request: Request) -> Response:
    """Validate journey parameters and return a structured confirmation payload."""
    serializer = JourneyValidateRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": "Please correct the highlighted journey fields.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "fields": serializer.errors,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    journey = build_validated_journey(serializer.validated_data)

    return Response(
        {
            "success": True,
            "message": "Journey details validated successfully.",
            "journey": journey,
            "next_step": "route_generation",
        },
        status=status.HTTP_200_OK,
    )
