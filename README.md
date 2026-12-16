# RouteWise AI — Weather-Intelligent Truck Routing & Risk Analysis Platform

## 1. Project Overview

**RouteWise AI** is a weather-aware truck routing and risk analysis platform designed to help truck drivers, fleet dispatchers, and logistics operators identify safer and more efficient travel corridors. Instead of optimizing solely for distance and duration, RouteWise AI evaluates forecasted weather conditions along the entire route against truck load weight and safety thresholds.

## 2. Project Objectives

- Generate three alternative truck-aware routes between an origin and destination.
- Divide each route into configurable weather checkpoints (10, 25, or 50-mile intervals).
- Estimate truck arrival times at each checkpoint and retrieve corresponding hourly weather forecasts (wind, rainfall, snowfall, temperature).
- Classify segment and route conditions into **Low**, **Moderate**, **High**, **Severe**, and **No Travel** categories using load-dependent thresholds.
- Recommend the safest eligible route using a priority-based scoring engine.
- Visualize routes, risk-colored segments, checkpoints, and a 0–48-hour weather heatmap in an interactive dashboard.

## 3. Technology Stack

### Frontend
- **React 19** + **Vite 6** + **TypeScript**
- **Tailwind CSS v4** (design-token-driven dashboard styling)
- **Lucide React** (consistent iconography)
- **React Router** (multi-view navigation)
- **Axios** (centralized API client)
- **MapLibre GL JS** (prepared in dependencies for interactive map rendering in Module 02+)

### Backend
- **Python 3.12+** (verified on Python 3.14)
- **Django 5.2** + **Django REST Framework**
- **django-cors-headers**
- **python-dotenv**

### Planned External Integrations (Modules 02–04)
- **HERE Routing API v8** & **HERE Geocoding API**
- **Open-Meteo Weather API**

## 4. Architecture

RouteWise AI uses a decoupled monorepo architecture separating the React SPA (`frontend/`) from the Django REST API (`backend/`). See [docs/architecture.md](docs/architecture.md) for the full Mermaid system diagram distinguishing implemented Module 01 components from planned Modules 02–04 services.

## 5. Folder Structure

```text
Track_Navigation/
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   │   ├── layout/          # Sidebar, Topbar, DashboardLayout
│   │   │   ├── common/          # Button, Card, Input, StatusBadge, EmptyState, etc.
│   │   │   └── dashboard/       # StatCard, WeatherCard, JourneyPlannerCard, etc.
│   │   ├── pages/               # OverviewPage, ComingSoonPage
│   │   ├── hooks/               # useBackendHealth
│   │   ├── services/            # apiClient, healthService
│   │   ├── types/               # API & dashboard TypeScript interfaces
│   │   ├── utils/               # Clearly labeled sample data & navigation config
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── index.css
│   ├── .env.example
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
├── backend/
│   ├── config/                  # Django settings, urls, asgi, wsgi
│   ├── api/                     # Health endpoint, structured exceptions, tests
│   ├── .env.example
│   ├── manage.py
│   └── requirements.txt
├── docs/
│   ├── architecture.md
│   └── MODULE_01.md
├── .env.example
├── .gitignore
└── README.md
```

## 6. Installation Instructions

### Prerequisites
- Python 3.12+
- Node.js 20+ and npm

### Backend Setup
```powershell
python -m venv backend/.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

### Frontend Setup
```powershell
cd frontend
npm install
Copy-Item .env.example .env
```

## 7. Frontend Startup Instructions

```powershell
cd frontend
npm run dev
```
The frontend development server starts at `http://localhost:5173`.

## 8. Backend Startup Instructions

```powershell
backend\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000
```
The Django REST API starts at `http://127.0.0.1:8000`.

## 9. Environment Configuration

- `backend/.env`: Controls `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and future `HERE_API_KEY` / `OPEN_METEO_BASE_URL` placeholders.
- `frontend/.env`: Controls `VITE_API_BASE_URL` (default `http://127.0.0.1:8000/api/v1`) and `VITE_API_TIMEOUT_MS`.
- Never commit `.env` files or API keys; `.gitignore` excludes them by default.

## 10. API Endpoints

### Health Check (Module 01)
`GET /api/v1/health/` → `{"status": "healthy", "service": "RouteWise AI API", "version": "1.0.0"}`

### Location Search (Module 02)
`GET /api/v1/locations/search/?q=Coimbatore`
- Proxies HERE Geocoding & Search API v7 (`HERE_API_KEY` remains backend-only).
- Returns normalized `{ id, title, address, city, state, country, latitude, longitude }`.

### Journey Validation (Module 02)
`POST /api/v1/journeys/validate/`
- Authoritatively validates `origin`, `destination` (distinct, valid coordinates), `departure_datetime` (timezone-aware, future), `departure_timezone` (IANA), and `load_weight_lb` (`> 0`).
- Returns `journey_id` (UUID) and `next_step: "route_generation"`.

### Route Generation & Selection (Module 03)
`POST /api/v1/routes/generate/`
- Uses the confirmed Module 02 journey payload to request up to 3 real alternative routes from `OSRM_BASE_URL` (`https://router.project-osrm.org` by default).
- Returns GeoJSON `LineString` geometries, `distance_km`, `duration_formatted`, timezone-aware `estimated_arrival_datetime`, navigation steps, and preliminary distance/duration comparison.

`POST /api/v1/routes/select/`
- Validates `journey_id` + `route_id` against generated routes and preserves the selected route for Module 04.

**Self-Hosted OSRM:** Update `OSRM_BASE_URL` in `backend/.env` to point to a private OSRM server for production SLA. Note that standard OSRM `driving` routes do not enforce truck height/weight/clearance restrictions.

### Weather Intelligence & Risk Analysis (Module 04)
`POST /api/v1/weather/analyze/`
- Samples route geometry at configurable 10, 25, or 50-mile intervals, batches deduplicated checkpoints through `WEATHER_PROVIDER` (default `open_meteo` with `models=best_match`), caches per-checkpoint forecasts for 15 minutes (`OPEN_METEO_CACHE_TTL_SECONDS=900`), and ranks routes by safety first.

#### Open-Meteo Attribution & Non-Commercial Usage Policy (CC BY 4.0)
- **Attribution:** Weather data used by RouteWise AI is provided by [Open-Meteo.com](https://open-meteo.com/) under the **Creative Commons Attribution 4.0 International (CC BY 4.0)** license. Attribution is displayed in the frontend wherever weather data appears.
- **Non-Commercial Restriction:** The free Open-Meteo endpoint (`https://api.open-meteo.com/v1`) is configured strictly for **non-commercial / educational assessment use** and respects Open-Meteo's per-minute, hourly, and daily rate limits via checkpoint caching, coordinate grid deduplication, and fail-fast HTTP `429` handling. For commercial deployment, upgrade to a commercial Open-Meteo plan or swap `WEATHER_PROVIDER` in `backend/.env`.

## 11. Testing Commands

```powershell
# Backend (30 tests)
backend\.venv\Scripts\python.exe backend\manage.py test api locations journeys routes

# Frontend (Vitest + TypeScript)
cd frontend
npm run typecheck
npm run test
```

## 12. Current Module Completion Status

- **Module 01 (Completed):** Monorepo foundation, Django REST API, `/api/v1/health/`, React + Tailwind v4 dashboard shell.
- **Module 02 (Completed):** `/plan-journey` UI, Geoapify Geocoding backend gateway (`/api/v1/locations/search/`), authoritative journey validation (`/api/v1/journeys/validate/`), MapLibre location preview.
- **Module 03 (Completed):** `/route-analysis` UI, OSRM multi-route generation (`/api/v1/routes/generate/`), route comparison cards, MapLibre GeoJSON polyline visualization, and route selection (`/api/v1/routes/select/`).
- **Module 03 Limitations:** Uses standard OSRM road routing (truck-specific height/weight restrictions not verified); weather forecast sampling and risk scoring belong to Module 04.

## 13. Future Module Roadmap

- **Module 03:** HERE Routing API v8 (3 truck-aware alternative routes + 10/25/50-mile checkpoints) & Open-Meteo hourly weather retrieval.
- **Module 04:** Load-dependent Risk Analysis & Priority Recommendation Engine + MapLibre GL JS colored route segments and 0–48h weather heatmap slider.
- **Module 05:** Settings persistence, optional SQLite journey history, and deployment hardening.
