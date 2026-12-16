# RouteWise AI — System Architecture

This document illustrates the RouteWise AI architecture and distinguishes **implemented Module 01 components** from **planned Modules 02–04 components**.

## Architecture Diagram

```mermaid
flowchart LR
    subgraph Implemented["Implemented in Modules 01–03"]
        FE["React + Vite + TS Frontend\n(Dashboard, /plan-journey, /route-analysis, MapLibre)"]
        API["Django REST API (/api/v1/)\n(/health/, /locations/search/, /journeys/validate/, /routes/*)"]
        GEO["Geoapify Geocoding API\n(Backend-Only Gateway)"]
        OSRM["OSRM Route Service\n(Up to 3 Real Alternatives)"]
    end

    subgraph Planned["Planned for Modules 04–05"]
        WS["Future Weather Service\n(Open-Meteo Hourly Forecasts\nMatched to Checkpoint ETAs)"]
        RE["Risk Analysis Engine\n(Wind/Rain/Snow + Load Weight\nLow -> No Travel Classification)"]
        REC["Route Recommendation\n(Priority-Based Ranking\nSafest Eligible Route)"]
    end

    FE -- "HTTP / JSON (Axios)" --> API
    API -- "GET /v1/geocode/autocomplete" --> GEO
    API -- "GET /route/v1/driving" --> OSRM
    API -. "Module 04" .-> WS
    WS -. "Module 04" .-> RE
    RE -. "Module 04" .-> REC
    REC -. "Risk Segments & 0-48h Heatmap" .-> FE

    classDef done fill:#101B2D,stroke:#36C5F0,color:#FFFFFF,stroke-width:2px
    classDef future fill:#F4F7FB,stroke:#263B53,color:#101B2D,stroke-dasharray: 5 5
    class FE,API,GEO,OSRM done
    class WS,RE,REC future
```

## Component Boundaries

### Existing (Module 01)
1. **Frontend (`frontend/src/`)**:
   - **Layout & Navigation**: `DashboardLayout`, `Sidebar` (with accessible `<dialog>` mobile drawer), `Topbar` (with live backend connection status).
   - **Service Layer**: `apiClient.ts` (Axios instance with timeout and error normalization) and `healthService.ts` (`GET /api/v1/health/`).
   - **State Hook**: `useBackendHealth.ts` tracking `checking`, `connected`, and `unavailable` states.
2. **Backend (`backend/`)**:
   - **Configuration**: Environment-driven `config/settings.py` using `python-dotenv` and `django-cors-headers`.
   - **API v1**: `api/views.py` (`health_check`), `api/exceptions.py` (structured JSON error envelope for DRF and 404/500 handlers).

### Planned (Modules 02–04)
- **Routing Service**: Integrates HERE Geocoding & Routing v8 to compute 3 truck-aware routes and slice them into 10, 25, or 50-mile checkpoints.
- **Weather Service**: Queries Open-Meteo hourly forecasts for each checkpoint's coordinates and estimated arrival timestamp.
- **Risk & Recommendation Engine**: Evaluates wind, rain, and snow against load-dependent truck safety rules and ranks routes by safety first.
