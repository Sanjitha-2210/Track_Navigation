"""Structured JSON error handlers for the RouteWise AI API."""
from typing import Any

from django.http import JsonResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(
    exc: Exception, context: dict[str, Any]
) -> Response | None:
    """Wrap DRF exception responses in a consistent structured envelope."""
    response = exception_handler(exc, context)
    if response is None:
        return Response(
            {
                "error": {
                    "code": "internal_server_error",
                    "message": "An unexpected server error occurred.",
                    "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                }
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    detail = response.data
    if isinstance(detail, dict) and "detail" in detail:
        message = str(detail["detail"])
    else:
        message = "Request could not be processed."

    response.data = {
        "error": {
            "code": getattr(exc, "default_code", "api_error"),
            "message": message,
            "status": response.status_code,
        }
    }
    return response


def json_404_handler(request: Any, exception: Exception | None = None) -> JsonResponse:
    """Return structured JSON for 404 Not Found responses."""
    return JsonResponse(
        {
            "error": {
                "code": "not_found",
                "message": "The requested API endpoint was not found.",
                "status": status.HTTP_404_NOT_FOUND,
            }
        },
        status=status.HTTP_404_NOT_FOUND,
    )


def json_500_handler(request: Any) -> JsonResponse:
    """Return structured JSON for unhandled 500 Server Error responses."""
    return JsonResponse(
        {
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected server error occurred.",
                "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
            }
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
