"""Root URL configuration for RouteWise AI backend."""
from django.urls import include, path

handler404 = "api.exceptions.json_404_handler"
handler500 = "api.exceptions.json_500_handler"

urlpatterns = [
    path("api/v1/", include("api.urls")),
    path("api/v1/locations/", include("locations.urls")),
    path("api/v1/journeys/", include("journeys.urls")),
    path("api/v1/routes/", include("routes.urls")),
    path("api/v1/weather/", include("weather.urls")),
]
