# Module 03 — Intelligent Multi-Route Generation & Comparison

## Overview
Module 03 integrates the **OSRM Route Service** (`OSRM_BASE_URL=https://router.project-osrm.org`) through Django to generate up to three real alternative road routes for a confirmed Module 02 journey, compare them by distance and duration, visualize their GeoJSON geometries in MapLibre GL JS, and preserve the driver's selected route for Module 04.

## Backend Architecture (`backend/routes/`)
- **`services/osrm_service.py`**: Calls `GET {OSRM_BASE_URL}/route/v1/driving/{originLng},{originLat};{destLng},{destLat}?alternatives=3&steps=true&overview=full&geometries=geojson` with connect/read timeouts (`4s` / `12s`), validates coordinates and GeoJSON `LineString` geometry, and handles `NoRoute`, timeouts, and HTTP/JSON errors safely.
- **`services/route_service.py`**: Normalizes each route into `Route A`, `Route B`, `Route C` with `distance_meters`, `distance_km`, `duration_seconds`, `duration_minutes`, `duration_formatted`, timezone-aware `estimated_arrival_datetime`, GeoJSON `LineString`, leg summaries, and navigation steps.
- **`services/route_comparison_service.py`**: Ranks routes using a transparent preliminary score (`0.5 * (distance / min_distance) + 0.5 * (duration / min_duration)`), annotates `Fastest`, `Shortest`, and `Preliminary Pick` badges, and computes relative distance/duration deltas. Weather risk is intentionally deferred to Module 04.
- **API Endpoints**:
  - `POST /api/v1/routes/generate/`: Validates the Module 02 journey contract, fetches OSRM alternatives, caches generated routes under `journey_id` (`LocMemCache`, 1h TTL), and returns routes + comparison + notices.
  - `POST /api/v1/routes/select/`: Verifies `route_id` belongs to `journey_id` and returns the preserved `journey` + `selected_route` (`next_step: "weather_analysis"`).

## Limitations & Self-Hosted OSRM
- **Public OSRM Demo Server**: Shared demonstration service with no SLA; replace `OSRM_BASE_URL` in `backend/.env` with your self-hosted OSRM instance URL (e.g. `http://osrm.internal:5000`) for production.
- **Truck-Routing Limitations**: Standard OSRM `driving` profile does not enforce truck height, width, weight, axle-load, or low-clearance restrictions. A visible notice is displayed in the UI and API response.
