"""URL routing for /api/v1/journeys/ endpoints."""
from django.urls import path

from journeys.views import validate_journey

urlpatterns = [
    path("validate/", validate_journey, name="journey-validate"),
]
