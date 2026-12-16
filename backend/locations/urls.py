"""URL routing for /api/v1/locations/ endpoints."""
from django.urls import path

from locations.views import location_search

urlpatterns = [
    path("search/", location_search, name="location-search"),
]
