"""URL routing for /api/v1/weather/ endpoints."""
from django.urls import path

from weather.views import analyze_weather_and_risk, point_weather_forecast

urlpatterns = [
    path("analyze/", analyze_weather_and_risk, name="weather-analyze"),
    path("forecast/", point_weather_forecast, name="weather-forecast"),
]
