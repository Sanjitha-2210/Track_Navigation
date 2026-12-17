"""Root URL configuration for RouteWise AI backend."""
from django.urls import include, path

from journeys.views import truck_profile_detail, truck_profiles_collection

handler404 = "api.exceptions.json_404_handler"
handler500 = "api.exceptions.json_500_handler"

urlpatterns = [
    path("api/v1/", include("api.urls")),
    path("api/v1/locations/", include("locations.urls")),
    path("api/v1/truck-profiles/", truck_profiles_collection, name="truck-profile-list"),
    path("api/v1/truck-profiles/<uuid:profile_id>/", truck_profile_detail, name="truck-profile-detail"),
    path("api/v1/journeys/", include("journeys.urls")),
    path("api/v1/routes/", include("routes.urls")),
    path("api/v1/weather/", include("weather.urls")),
    path("api/v1/restrictions/", include("restrictions.urls")),
]
