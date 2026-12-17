import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import type { ValidatedJourney } from "../../types/journey";
import type { WeatherAnalyzeResponse } from "../../types/weather";
import { RiskAnalyticsPage } from "../RiskAnalyticsPage";

const MOCK_JOURNEY: ValidatedJourney = {
  journey_id: "ra-j1",
  origin: { id: "o1", name: "Bengaluru", address: "Bengaluru", city: "Bengaluru", state: "KA", country: "India", latitude: 12.97, longitude: 77.59 },
  destination: { id: "d1", name: "Chennai", address: "Chennai", city: "Chennai", state: "TN", country: "India", latitude: 13.08, longitude: 80.27 },
  departure_datetime: "2026-12-20T08:00:00+05:30",
  departure_timezone: "Asia/Kolkata",
  load_weight_lb: 44092,
  validation_status: "valid",
};

const MOCK_ANALYSIS: WeatherAnalyzeResponse = {
  success: true,
  journey_id: "ra-j1",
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
      },
      risk_assessment: {
        overall_risk_level: "CRITICAL",
        eligibility: "INELIGIBLE",
        risk_score: 100,
        scoring_method: "weighted",
        weather_risk: {
          level: "LOW",
          score: 10,
          reasons: ["Clear weather"],
          advisory_factors: [],
        },
        truck_compatibility: {
          status: "VIOLATION",
          eligible: false,
          violation_count: 1,
          warning_count: 0,
          compatible_count: 0,
          unknown_count: 0,
        },
        road_hazard_risk: {
          level: "CRITICAL",
          hazard_count: 1,
          hazards: [],
        },
        data_coverage: {
          status: "PARTIAL",
          weather_available: true,
          restrictions_coverage: "PARTIAL",
          notice: "1 violation found.",
        },
        reasons: ["Truck height (4.2 m) exceeds bridge clearance (3.8 m)."],
        warnings: ["Narrow road ahead."],
        truck_certified: false,
        disclosure: "Not truck-certified.",
        attribution: [
          "Weather data by Open-Meteo.com (CC BY 4.0)",
          "© OpenStreetMap contributors (ODbL)",
        ],
      },
      is_recommended_safe_route: false,
    },
  ],
  recommendation: {
    recommended_route_id: null,
    route_name: null,
    no_suitable_route: true,
    reason: "No suitable route found.",
    ranking_criteria: ["1. Truck restriction eligibility"],
  },
  heatmap_hours: [],
};

describe("RiskAnalyticsPage", () => {
  it("renders Module 06 combined risk assessment breakdown", () => {
    render(
      <MemoryRouter
        initialEntries={[
          { pathname: "/risk-analytics", state: { validatedJourney: MOCK_JOURNEY, analysis: MOCK_ANALYSIS } },
        ]}
      >
        <Routes>
          <Route path="/risk-analytics" element={<RiskAnalyticsPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText("INELIGIBLE")).toBeInTheDocument();
    expect(screen.getByText("Overall: CRITICAL")).toBeInTheDocument();
    expect(screen.getByText("VIOLATION")).toBeInTheDocument();
    expect(screen.getByText("100 / 100")).toBeInTheDocument();
    expect(screen.getByText(/PARTIAL \(PARTIAL\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Truck height \(4\.2 m\) exceeds bridge clearance/i)).toBeInTheDocument();
  });
});
