# Module 02 — Intelligent Journey Planning & Location Intelligence

## Overview
Module 02 transforms the `/plan-journey` route into a full journey configuration and location intelligence workflow powered by the HERE Geocoding & Search API v7 (via the Django backend gateway) and authoritative backend validation.

## Architecture & Workflow
1. **Frontend (`/plan-journey`)**:
   - `PlanJourneyPage` orchestrates `JourneyProgress`, `LocationField` (`LocationAutocomplete` with 350 ms debounce, `AbortController`, keyboard navigation, and ARIA combobox semantics), `JourneyDateTime` (local timezone preserved), `LoadWeightInput` (positive `lb` values + quick presets), `JourneyMapPreview` (MapLibre GL JS markers & bounds fitting), `JourneyReview`, and `JourneyConfirmation`.
2. **Backend (`/api/v1/locations/` & `/api/v1/journeys/`)**:
   - `locations/services.py` calls `GET https://geocode.search.hereapi.com/v1/geocode` with `HERE_API_KEY` kept strictly on the server, normalizes `items` into `{ id, title, address, city, state, country, latitude, longitude }`, and maps timeouts (`504`), rate limits (`429`), auth errors (`502`), missing key (`503`), and malformed responses (`502`) to structured JSON errors.
   - `journeys/validators.py`, `journeys/serializers.py`, and `journeys/services.py` validate coordinates, distinct origin/destination, IANA timezone + future departure datetime, and positive cargo weight, returning a UUID4 `journey_id` confirmation payload.

## API Contracts
- `GET /api/v1/locations/search/?q=<query>&limit=6`
  - `200 OK`: `{"success": true, "results": [...]}`
  - `400 Bad Request`: invalid/empty/oversized query
  - `503 Service Unavailable`: `HERE_API_KEY` not configured
- `POST /api/v1/journeys/validate/`
  - `200 OK`: `{"success": true, "message": "...", "journey": {..., "validation_status": "valid"}, "next_step": "route_generation"}`
  - `400 Bad Request`: structured field-level validation errors

## Security & Limitations
- `HERE_API_KEY` is never exposed to the browser, Vite env, or API responses.
- No database persistence or route generation is performed in Module 02 (route generation belongs to Module 03).
