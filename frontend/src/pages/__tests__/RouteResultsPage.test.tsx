import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RouteResultsPage } from "../RouteResultsPage";
import * as routeService from "../../services/routeService";
import type { ValidatedJourney } from "../../types/journey";

vi.mock("../../services/routeService");

const SAMPLE_JOURNEY: ValidatedJourney = {
  journey_id: "journey-123",
  origin: {
    id: "geo:coim",
    name: "Coimbatore",
    address: "Coimbatore, TN, India",
    city: "Coimbatore",
    state: "Tamil Nadu",
    country: "India",
    latitude: 11.001812,
    longitude: 76.962842,
  },
  destination: {
    id: "geo:chen",
    name: "Chennai",
    address: "Chennai, TN, India",
    city: "Chennai",
    state: "Tamil Nadu",
    country: "India",
    latitude: 13.083694,
    longitude: 80.270186,
  },
  departure_datetime: "2026-12-20T08:00:00+05:30",
  departure_timezone: "Asia/Kolkata",
  load_weight_lb: 35000,
  validation_status: "valid",
};

const MOCK_ROUTES_RESPONSE = {
  success: true,
  journey_id: "journey-123",
  alternatives_count: 2,
  alternatives_notice:
    "OSRM returned 2 drivable routes for this corridor (fewer than 3 alternatives were available).",
  truck_notice:
    "Routes are based on standard road-routing data. Truck-specific road restrictions have not yet been verified.",
  comparison: {
    shortest_route_id: "journey-123-route-b",
    fastest_route_id: "journey-123-route-a",
    preliminary_recommended_route_id: "journey-123-route-a",
    scoring_method: "50% normalized distance + 50% normalized duration",
  },
  routes: [
    {
      route_id: "journey-123-route-a",
      route_name: "Route A",
      provider: "osrm",
      distance_meters: 502400,
      distance_km: 502.4,
      duration_seconds: 28800,
      duration_minutes: 480,
      duration_formatted: "8h",
      estimated_arrival_datetime: "2026-12-20T16:00:00+05:30",
      summary: "NH 544 → NH 48",
      geometry: {
        type: "LineString" as const,
        coordinates: [
          [76.962842, 11.001812] as [number, number],
          [80.270186, 13.083694] as [number, number],
        ],
      },
      steps: [
        {
          road_name: "NH 544",
          maneuver_type: "depart",
          maneuver_modifier: "straight",
          distance_meters: 250000,
          duration_seconds: 14400,
        },
      ],
      delta_distance_km: 12.4,
      delta_duration_minutes: 0,
      preliminary_score: 1.01,
      badges: ["Fastest", "Preliminary Pick"],
    },
    {
      route_id: "journey-123-route-b",
      route_name: "Route B",
      provider: "osrm",
      distance_meters: 490000,
      distance_km: 490.0,
      duration_seconds: 31200,
      duration_minutes: 520,
      duration_formatted: "8h 40m",
      estimated_arrival_datetime: "2026-12-20T16:40:00+05:30",
      summary: "NH 79",
      geometry: {
        type: "LineString" as const,
        coordinates: [
          [76.962842, 11.001812] as [number, number],
          [80.270186, 13.083694] as [number, number],
        ],
      },
      steps: [],
      delta_distance_km: 0,
      delta_duration_minutes: 40,
      preliminary_score: 1.04,
      badges: ["Shortest"],
    },
  ],
};

function renderWithJourney(journey: ValidatedJourney | null) {
  return render(
    <MemoryRouter
      initialEntries={[
        {
          pathname: "/route-analysis",
          state: journey ? { validatedJourney: journey } : undefined,
        },
      ]}
    >
      <Routes>
        <Route path="/route-analysis" element={<RouteResultsPage />} />
        <Route path="/plan-journey" element={<div>Plan Journey Page</div>} />
        <Route
          path="/weather-intelligence"
          element={<div>Weather Intelligence Placeholder</div>}
        />
      </Routes>
    </MemoryRouter>
  );
}

describe("RouteResultsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders empty state when navigated without a confirmed journey", () => {
    renderWithJourney(null);
    expect(screen.getByText("No Confirmed Journey Selected")).toBeInTheDocument();
  });

  it("renders routes, truck notice, details expansion, and selection confirmation", async () => {
    const user = userEvent.setup();
    vi.mocked(routeService.generateRoutes).mockResolvedValueOnce(MOCK_ROUTES_RESPONSE);
    vi.mocked(routeService.selectRoute).mockResolvedValueOnce({
      success: true,
      message: "Route B selected and preserved for weather analysis.",
      journey_id: "journey-123",
      journey: SAMPLE_JOURNEY,
      selected_route: MOCK_ROUTES_RESPONSE.routes[1],
      next_step: "weather_analysis",
    });

    renderWithJourney(SAMPLE_JOURNEY);

    expect(
      await screen.findByText("Route Options (2)")
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Truck-specific road restrictions have not yet been verified/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/OSRM returned 2 drivable routes/i)
    ).toBeInTheDocument();

    // Expand Route A details
    const detailBtns = screen.getAllByRole("button", { name: /View Details/i });
    await user.click(detailBtns[0]);
    expect(screen.getByText("NH 544 → NH 48")).toBeInTheDocument();

    // Select Route B
    const selectBtn = screen.getByRole("button", { name: /^Select Route$/i });
    await user.click(selectBtn);

    // Confirm Selected Route
    await user.click(
      screen.getByRole("button", { name: /Confirm Selected Route/i })
    );

    expect(
      await screen.findByText("Route B Confirmed")
    ).toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: /Continue to Weather Intelligence/i })
    );
    expect(
      await screen.findByText("Weather Intelligence Placeholder")
    ).toBeInTheDocument();
  });

  it("renders error state with retry when route generation fails", async () => {
    const user = userEvent.setup();
    vi.mocked(routeService.generateRoutes)
      .mockRejectedValueOnce({
        kind: "timeout",
        message: "Routing service timed out. Please retry.",
      })
      .mockResolvedValueOnce(MOCK_ROUTES_RESPONSE);

    renderWithJourney(SAMPLE_JOURNEY);

    expect(
      await screen.findByText("Unable to Generate Routes")
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Retry/i }));

    await waitFor(() => {
      expect(screen.getByText("Route Options (2)")).toBeInTheDocument();
    });
  });
});
