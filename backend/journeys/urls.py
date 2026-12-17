"""URL routing for /api/v1/journeys/ endpoints."""
from django.urls import path

from journeys.views import (
    list_journeys,
    retrieve_journey,
    retrieve_journey_analysis,
    validate_journey,
)

urlpatterns = [
    path("", list_journeys, name="journey-list"),
    path("validate/", validate_journey, name="journey-validate"),
    path("<uuid:journey_id>/", retrieve_journey, name="journey-detail"),
    path("<uuid:journey_id>/analysis/", retrieve_journey_analysis, name="journey-analysis"),
]
