import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ActiveJourneyProvider } from "../../context/ActiveJourneyContext";
import * as routeService from "../../services/routeService";
import * as weatherService from "../../services/weatherService";
import type { ValidatedJourney } from "../../types/journey";
import type { WeatherAnalyzeResponse } from "../../types/weather";
import { RouteResultsPage } from "../RouteResultsPage";
import { WeatherIntelligencePage } from "../WeatherIntelligencePage";

vi.mock("../../components/weather/WeatherRiskMap", () => ({
  WeatherRiskMap: () => <div data-testid="mock-weather-map">Map</div>,
}));

const MOCK_JOURNEY: ValidatedJourney = {
  journey_id: "j-test-001",
  origin: { id: "o1", name: "Bengaluru", address: "Bengaluru, KA", city: "Bengaluru", state: "Karnataka", country: "India", latitude: 12.9716, longitude: 77.5946 },
  destination: { id: "d1", name: "Chennai", address: "Chennai, TN", city: "Chennai", state: "Tamil Nadu", country: "India", latitude: 13.0827, longitude: 80.2707 },
  departure_datetime: "2026-12-20T08:00:00+05:30",
  departure_timezone: "Asia/Kolkata",
  load_weight_lb: 44092,
  validation_status: "valid",
};

const MOCK_RESPONSE: WeatherAnalyzeResponse = {
  success: true,
  journey_id: "j-test-001",
  interval_miles: 25,
  load_weight_lb: 44092,
  routes: [
    {
      route_id: "r1",
      route_name: "Route A",
      distance_km: 320,
      duration_seconds: 18000,
      duration_formatted: "5h",
      estimated_arrival_datetime: "2026-12-20T13:00:00+05:30",
      checkpoints: [],
      segments: [],
      risk_summary: {
        overall_risk_level: "Low",
        average_risk_score: 10,
        severe_risk_miles: 0,
        high_risk_miles: 0,
        no_travel_miles: 0,
        eligible: false,
        weather_eligible: true,
        restriction_eligible: false,
      },
      restrictions: {
        route_id: "r1",
        route_name: "Route A",
        status: "VIOLATION",
        eligible_for_truck: false,
        data_coverage: "PARTIAL",
        coverage_notice: "1 confirmed bridge height violation.",
        attribution: "© OpenStreetMap contributors (ODbL)",
        violation_count: 1,
        warning_count: 0,
        compatible_count: 0,
        unknown_count: 0,
        findings: [
          {
            source_id: "way/101",
            source: "osm_overpass",
            attribution: "© OpenStreetMap contributors (ODbL)",
            restriction_type: "LOW_CLEARANCE_BRIDGE",
            status: "VIOLATION",
            severity: "CRITICAL",
            road_name: "Old Rail Bridge",
            latitude: 12.97,
            longitude: 77.6,
            distance_from_route_m: 12,
            truck_value: 4.2,
            limit_value: 3.8,
            unit: "m",
            message: "Truck height (4.2 m) exceeds clearance limit (3.8 m).",
          },
        ],
      },
      is_recommended_safe_route: false,
    },
    {
      route_id: "r2",
      route_name: "Route B",
      distance_km: 345,
      duration_seconds: 19200,
      duration_formatted: "5h 20m",
      estimated_arrival_datetime: "2026-12-20T13:20:00+05:30",
      checkpoints: [],
      segments: [],
      risk_summary: {
        overall_risk_level: "Low",
        average_risk_score: 12,
        severe_risk_miles: 0,
        high_risk_miles: 0,
        no_travel_miles: 0,
        eligible: true,
        weather_eligible: true,
        restriction_eligible: true,
      },
      restrictions: {
        route_id: "r2",
        route_name: "Route B",
        status: "UNKNOWN",
        eligible_for_truck: true,
        data_coverage: "UNKNOWN",
        coverage_notice: "Missing restriction data is treated as UNKNOWN, not SAFE.",
        attribution: "© OpenStreetMap contributors (ODbL)",
        violation_count: 0,
        warning_count: 0,
        compatible_count: 0,
        unknown_count: 0,
        findings: [],
      },
      is_recommended_safe_route: true,
    },
  ],
  recommendation: {
    recommended_route_id: "r2",
    route_name: "Route B",
    recommendation_status: "RECOMMENDED_WITH_CAUTION",
    no_suitable_route: false,
    confidence: "LOW",
    data_coverage: "PARTIAL",
    reason: "Recommended as the safest suitable corridor.",
    selection_reasons: ["Truck compatibility: UNKNOWN (0 confirmed violations)."],
    rejected_routes: [
      {
        route_id: "r1",
        route_name: "Route A",
        eligibility: "INELIGIBLE",
        overall_risk_level: "CRITICAL",
        reasons: ["Truck height (4.2 m) exceeds clearance limit (3.8 m)."],
      },
    ],
    unknown_info: ["Route B: OpenStreetMap restriction coverage is UNKNOWN; route is not truck-certified."],
    ranking_criteria: ["1. Truck restriction eligibility (0 confirmed violations)"],
  },
  heatmap_hours: [],
};

describe("WeatherIntelligencePage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders combined weather and truck restriction comparison", async () => {
    vi.spyOn(weatherService, "analyzeWeatherAndRisk").mockResolvedValueOnce(MOCK_RESPONSE);

    render(
      <MemoryRouter
        initialEntries={[{ pathname: "/weather-intelligence", state: { validatedJourney: MOCK_JOURNEY } }]}
      >
        <Routes>
          <Route path="/weather-intelligence" element={<WeatherIntelligencePage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Safest Recommended: Route B/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Weather source: Open-Meteo/i)).toBeInTheDocument();
    expect(screen.getByText(/Truck Violation \(1\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Restrictions: UNKNOWN/i)).toBeInTheDocument();
    expect(screen.getByText(/Confidence: LOW/i)).toBeInTheDocument();
    expect(screen.getByText(/Why Other Routes Were Not Selected/i)).toBeInTheDocument();
  });

  it("renders No Suitable Route Found when all routes are ineligible", async () => {
    vi.spyOn(weatherService, "analyzeWeatherAndRisk").mockResolvedValueOnce({
      ...MOCK_RESPONSE,
      recommendation: {
        recommended_route_id: null,
        route_name: null,
        no_suitable_route: true,
        reason: "No suitable route found. All candidate routes are ineligible.",
        ranking_criteria: [],
      },
    });

    render(
      <MemoryRouter
        initialEntries={[{ pathname: "/weather-intelligence", state: { validatedJourney: MOCK_JOURNEY } }]}
      >
        <Routes>
          <Route path="/weather-intelligence" element={<WeatherIntelligencePage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("No Suitable Route Found")).toBeInTheDocument();
    });
  });

  it("renders API error state on failure", async () => {
    vi.spyOn(weatherService, "analyzeWeatherAndRisk").mockRejectedValueOnce({
      kind: "server",
      message: "Weather forecast service is currently unavailable.",
    });

    render(
      <MemoryRouter
        initialEntries={[{ pathname: "/weather-intelligence", state: { validatedJourney: MOCK_JOURNEY } }]}
      >
        <Routes>
          <Route path="/weather-intelligence" element={<WeatherIntelligencePage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Weather Analysis Failed/i)).toBeInTheDocument();
      expect(
        screen.getByText(/Weather forecast service is currently unavailable./i)
      ).toBeInTheDocument();
    });
  });

  it("preserves active journey when navigating via sidebar links without route state", async () => {
    const user = userEvent.setup();
    vi.spyOn(weatherService, "analyzeWeatherAndRisk").mockResolvedValue(MOCK_RESPONSE);
    vi.spyOn(routeService, "generateRoutes").mockResolvedValue({
      success: true,
      journey_id: MOCK_JOURNEY.journey_id,
      routes: [],
      comparison: {
        shortest_route_id: null,
        fastest_route_id: null,
        preliminary_recommended_route_id: null,
        scoring_method: "50/50",
      },
      alternatives_count: 0,
      alternatives_notice: null,
      truck_notice: "OSRM notice",
    });

    render(
      <MemoryRouter
        initialEntries={[{ pathname: "/weather-intelligence", state: { validatedJourney: MOCK_JOURNEY } }]}
      >
        <ActiveJourneyProvider>
          <nav>
            <Link to="/route-analysis">Route Analysis</Link>
            <Link to="/weather-intelligence">Weather Intelligence</Link>
          </nav>
          <Routes>
            <Route path="/route-analysis" element={<RouteResultsPage />} />
            <Route path="/weather-intelligence" element={<WeatherIntelligencePage />} />
          </Routes>
        </ActiveJourneyProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Safest Recommended: Route B/i)).toBeInTheDocument();
    });

    // Click plain sidebar link (no location.state) to Route Analysis
    await user.click(screen.getByRole("link", { name: "Route Analysis" }));
    await waitFor(() => {
      expect(screen.queryByText(/No Confirmed Journey Selected/i)).not.toBeInTheDocument();
      expect(screen.getByText(/Bengaluru/i)).toBeInTheDocument();
    });

    // Click plain sidebar link back to Weather Intelligence
    await user.click(screen.getByRole("link", { name: "Weather Intelligence" }));
    await waitFor(() => {
      expect(screen.queryByText(/No Confirmed Route Selected/i)).not.toBeInTheDocument();
      expect(screen.getByText(/Safest Recommended: Route B/i)).toBeInTheDocument();
    });
  });
});
