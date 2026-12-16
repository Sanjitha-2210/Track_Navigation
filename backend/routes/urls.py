"""URL routing for /api/v1/routes/ endpoints."""
from django.urls import path

from routes.views import generate_routes, select_route

urlpatterns = [
    path("generate/", generate_routes, name="routes-generate"),
    path("select/", select_route, name="routes-select"),
]
