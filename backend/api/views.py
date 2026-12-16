"""API views for RouteWise AI Module 01."""
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response


@api_view(["GET"])
def health_check(request: Request) -> Response:
    """Return service health metadata for frontend connectivity checks."""
    return Response(
        {
            "status": "healthy",
            "service": "RouteWise AI API",
            "version": "1.0.0",
        },
        status=status.HTTP_200_OK,
    )
