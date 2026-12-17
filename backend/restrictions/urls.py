"""URL routing for /api/v1/restrictions/ endpoints."""
from django.urls import path

from restrictions.views import analyze_route_restrictions

urlpatterns = [
    path("analyze/", analyze_route_restrictions, name="restrictions-analyze"),
]
