"""
Django settings for RouteWise AI backend.

All sensitive settings (SECRET_KEY, DEBUG, ALLOWED_HOSTS, CORS) are driven by
environment variables loaded via python-dotenv.
"""
import os
from pathlib import Path

from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env file if present in backend/
load_dotenv(BASE_DIR / ".env")


def _parse_csv_env(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


DEBUG = os.getenv("DJANGO_DEBUG", "False").strip().lower() in ("true", "1", "yes")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "").strip()
if not SECRET_KEY:
    if DEBUG:
        # Ephemeral dev fallback only when DEBUG=True and env var is omitted
        SECRET_KEY = get_random_secret_key()
    else:
        raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is False.")

ALLOWED_HOSTS = _parse_csv_env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "corsheaders",
    "api",
    "locations",
    "journeys",
    "routes",
    "weather",
    "restrictions",
]

MIDDLEWARE = [
    "api.middleware.RequestIdMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Module 01 requires no persistent database models; keep minimal sqlite config
# for Django test runner compatibility without adding unnecessary models.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# CORS configuration for frontend development server
CORS_ALLOWED_ORIGINS = _parse_csv_env(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)

# Django REST Framework configuration
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "EXCEPTION_HANDLER": "api.exceptions.custom_exception_handler",
    "UNAUTHENTICATED_USER": None,
}

# External service configuration (API keys are backend-only)
GEOAPIFY_API_KEY = os.getenv("GEOAPIFY_API_KEY", "").strip()
GEOAPIFY_BASE_URL = os.getenv(
    "GEOAPIFY_BASE_URL", "https://api.geoapify.com/v1"
).strip()
GEOAPIFY_TIMEOUT_SECONDS = float(
    os.getenv("GEOAPIFY_TIMEOUT_SECONDS", "6.0")
)
FREEROUTE_API_KEY = os.getenv("FREEROUTE_API_KEY", "").strip()
FREEROUTE_BASE_URL = os.getenv(
    "FREEROUTE_BASE_URL", "https://api.maps.freeroute.org"
).strip()
FREEROUTE_TIMEOUT_SECONDS = float(
    os.getenv("FREEROUTE_TIMEOUT_SECONDS", "6.0")
)
HERE_API_KEY = os.getenv("HERE_API_KEY", "").strip()
HERE_GEOCODE_TIMEOUT_SECONDS = float(
    os.getenv("HERE_GEOCODE_TIMEOUT_SECONDS", "6.0")
)
HERE_ROUTING_BASE_URL = os.getenv(
    "HERE_ROUTING_BASE_URL", "https://router.hereapi.com/v8"
)
HERE_GEOCODE_BASE_URL = os.getenv(
    "HERE_GEOCODE_BASE_URL", "https://geocode.search.hereapi.com/v1"
)
WEATHER_PROVIDER = os.getenv("WEATHER_PROVIDER", "open_meteo").strip()
WEATHER_PRIMARY_PROVIDER = os.getenv("WEATHER_PRIMARY_PROVIDER", "open_meteo").strip()
WEATHER_FALLBACK_PROVIDER = os.getenv("WEATHER_FALLBACK_PROVIDER", "weatherapi").strip()
WEATHERAPI_API_KEY = os.getenv("WEATHERAPI_API_KEY", "").strip()
WEATHERAPI_BASE_URL = os.getenv(
    "WEATHERAPI_BASE_URL", "https://api.weatherapi.com/v1"
).strip()
WEATHERAPI_TIMEOUT_SECONDS = float(os.getenv("WEATHERAPI_TIMEOUT_SECONDS", "10.0"))
WEATHERAPI_FORECAST_DAYS = int(os.getenv("WEATHERAPI_FORECAST_DAYS", "3"))
WEATHERAPI_CACHE_TTL_SECONDS = int(os.getenv("WEATHERAPI_CACHE_TTL_SECONDS", "900"))
OPEN_METEO_BASE_URL = os.getenv(
    "OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1"
).strip()
OPEN_METEO_MODEL = os.getenv("OPEN_METEO_MODEL", "best_match").strip()
OPEN_METEO_TIMEOUT_SECONDS = float(
    os.getenv("OPEN_METEO_TIMEOUT_SECONDS", "12.0")
)
OPEN_METEO_FORECAST_DAYS = int(os.getenv("OPEN_METEO_FORECAST_DAYS", "7"))
OPEN_METEO_DEFAULT_TIMEZONE = os.getenv(
    "OPEN_METEO_DEFAULT_TIMEZONE", "Asia/Kolkata"
).strip()
OPEN_METEO_CACHE_TTL_SECONDS = int(
    os.getenv("OPEN_METEO_CACHE_TTL_SECONDS", "900")
)
ROUTING_PROVIDER = os.getenv("ROUTING_PROVIDER", "valhalla").strip().lower()
VALHALLA_BASE_URL = os.getenv(
    "VALHALLA_BASE_URL", "https://valhalla1.openstreetmap.de"
).strip()
VALHALLA_TIMEOUT_SECONDS = float(os.getenv("VALHALLA_TIMEOUT_SECONDS", "15.0"))
ROUTING_CACHE_TTL_SECONDS = int(os.getenv("ROUTING_CACHE_TTL_SECONDS", "1800"))
OSRM_BASE_URL = os.getenv(
    "OSRM_BASE_URL", "https://router.project-osrm.org"
).strip()
OSRM_TIMEOUT_SECONDS = float(os.getenv("OSRM_TIMEOUT_SECONDS", "8.0"))
OVERPASS_BASE_URL = os.getenv(
    "OVERPASS_BASE_URL", "https://overpass-api.de/api/interpreter"
).strip()
OVERPASS_TIMEOUT_SECONDS = float(os.getenv("OVERPASS_TIMEOUT_SECONDS", "15.0"))
OVERPASS_CACHE_TTL_SECONDS = int(os.getenv("OVERPASS_CACHE_TTL_SECONDS", "1800"))

# Persistent local file-based cache so route and weather caches survive dev server restarts
DJANGO_CACHE_DIR = Path(
    os.getenv("DJANGO_CACHE_DIR", str(BASE_DIR / ".django_cache"))
)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": str(DJANGO_CACHE_DIR),
        "TIMEOUT": 900,
        "OPTIONS": {
            "MAX_ENTRIES": 5000,
            "CULL_FREQUENCY": 4,
        },
    }
}

# Structured console logging for weather telemetry and cache diagnostics
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "weather_structured": {
            "format": "[%(asctime)s] %(levelname)s %(name)s %(message)s",
            "datefmt": "%Y-%m-%dT%H:%M:%SZ",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "weather_structured",
        },
    },
    "loggers": {
        "weather.open_meteo": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "weather.services.open_meteo_service": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "weather.views": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "weather.weatherapi": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "weather.provider": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "restrictions.overpass": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "restrictions.views": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "routes.valhalla": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "routes.osrm": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "routes.views": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "api.http_client": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "api.performance": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
