import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PlanJourneyPage } from "../PlanJourneyPage";
import * as locationService from "../../services/locationService";
import * as journeyService from "../../services/journeyService";
import * as routeService from "../../services/routeService";
import * as truckProfileService from "../../services/truckProfileService";
import * as weatherService from "../../services/weatherService";

vi.mock("../../services/locationService");
vi.mock("../../services/journeyService");
vi.mock("../../services/routeService");
vi.mock("../../services/truckProfileService");
vi.mock("../../services/weatherService");

const COIMBATORE_SUGGESTION = {
  id: "here:coimbatore",
  title: "Coimbatore Hub",
  address: "Coimbatore, Tamil Nadu, India",
  city: "Coimbatore",
  state: "Tamil Nadu",
  country: "India",
  latitude: 11.0168,
  longitude: 76.9558,
};

const CHENNAI_SUGGESTION = {
  id: "here:chennai",
  title: "Chennai Port",
  address: "Chennai, Tamil Nadu, India",
  city: "Chennai",
  state: "Tamil Nadu",
  country: "India",
  latitude: 13.0827,
  longitude: 80.2707,
};

function renderJourneyPage() {
  return render(
    <MemoryRouter initialEntries={["/plan-journey"]}>
      <Routes>
        <Route path="/plan-journey" element={<PlanJourneyPage />} />
        <Route
          path="/route-analysis"
          element={<div>Route Analysis Placeholder</div>}
        />
        <Route
          path="/weather-intelligence"
          element={<div>Weather Comparison Placeholder</div>}
        />
      </Routes>
    </MemoryRouter>
  );
}

async function selectOriginAndDestination(user: ReturnType<typeof userEvent.setup>) {
  vi.mocked(locationService.searchLocations).mockImplementation(async (q) => {
    if (q.toLowerCase().includes("coim")) return [COIMBATORE_SUGGESTION];
    if (q.toLowerCase().includes("chen")) return [CHENNAI_SUGGESTION];
    return [];
  });

  const originInput = screen.getByPlaceholderText("Enter pickup location");
  await user.type(originInput, "Coimbatore");
  const originOption = await screen.findByText(
    "Coimbatore Hub",
    {},
    { timeout: 3000 }
  );
  fireEvent.mouseDown(originOption);

  const destInput = screen.getByPlaceholderText("Enter delivery destination");
  await user.type(destInput, "Chennai");
  const destOption = await screen.findByText(
    "Chennai Port",
    {},
    { timeout: 3000 }
  );
  fireEvent.mouseDown(destOption);
}

describe("PlanJourneyPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(locationService.searchLocations).mockResolvedValue([]);
    vi.mocked(truckProfileService.listSavedTruckProfiles).mockResolvedValue([]);
  });

  it("renders inline workflow steps and disables submission initially", () => {
    renderJourneyPage();
    expect(screen.getByText("Plan a Safer Truck Route")).toBeInTheDocument();
    expect(screen.getByText(/1\. Journey Details/)).toBeInTheDocument();
    expect(screen.getByText(/2\. Route Options/)).toBeInTheDocument();
    expect(screen.getByText(/3\. Weather Analysis/)).toBeInTheDocument();
    expect(screen.getByText(/4\. Risk Assessment/)).toBeInTheDocument();
    expect(screen.queryByText(/Upcoming/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Open-Meteo: Ready/i)).not.toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: /Validate & Submit/i })
    ).toBeDisabled();
    expect(
      screen.getByRole("button", { name: /Review Journey/i })
    ).toBeDisabled();
    expect(
      screen.getByRole("button", { name: /Calculate Safer Routes/i })
    ).toBeDisabled();
  });

  it("supports origin and destination autocomplete selection and swapping", async () => {
    const user = userEvent.setup();
    renderJourneyPage();

    await selectOriginAndDestination(user);

    const originInput = screen.getByPlaceholderText(
      "Enter pickup location"
    ) as HTMLInputElement;
    const destInput = screen.getByPlaceholderText(
      "Enter delivery destination"
    ) as HTMLInputElement;

    expect(originInput.value).toBe("Coimbatore Hub");
    expect(destInput.value).toBe("Chennai Port");

    await user.click(screen.getByRole("button", { name: /Swap Locations/i }));

    expect(originInput.value).toBe("Chennai Port");
    expect(destInput.value).toBe("Coimbatore Hub");
  });

  it("validates past departure date", async () => {
    const user = userEvent.setup();
    renderJourneyPage();

    await selectOriginAndDestination(user);

    const submitBtn = screen.getByRole("button", {
      name: /Validate & Submit/i,
    });
    expect(submitBtn).toBeEnabled();

    // Past date
    const dateInput = screen.getByLabelText("Departure Date");
    await user.clear(dateInput);
    await user.type(dateInput, "2020-01-01");

    expect(
      screen.getByText("Departure date cannot be in the past.")
    ).toBeInTheDocument();
    expect(submitBtn).toBeDisabled();

    // Restore valid future date
    await user.clear(dateInput);
    await user.type(dateInput, "2027-01-15");
    expect(submitBtn).toBeEnabled();
  });

  it("submits valid journey and renders confirmation panel", async () => {
    const user = userEvent.setup();
    vi.mocked(journeyService.validateJourney).mockResolvedValueOnce({
      success: true,
      message: "Journey details validated successfully.",
      next_step: "route_generation",
      journey: {
        journey_id: "11111111-2222-3333-4444-555555555555",
        origin: {
          id: COIMBATORE_SUGGESTION.id,
          name: COIMBATORE_SUGGESTION.title,
          address: COIMBATORE_SUGGESTION.address,
          city: COIMBATORE_SUGGESTION.city,
          state: COIMBATORE_SUGGESTION.state,
          country: COIMBATORE_SUGGESTION.country,
          latitude: COIMBATORE_SUGGESTION.latitude,
          longitude: COIMBATORE_SUGGESTION.longitude,
        },
        destination: {
          id: CHENNAI_SUGGESTION.id,
          name: CHENNAI_SUGGESTION.title,
          address: CHENNAI_SUGGESTION.address,
          city: CHENNAI_SUGGESTION.city,
          state: CHENNAI_SUGGESTION.state,
          country: CHENNAI_SUGGESTION.country,
          latitude: CHENNAI_SUGGESTION.latitude,
          longitude: CHENNAI_SUGGESTION.longitude,
        },
        departure_datetime: "2026-12-20T08:00:00+05:30",
        departure_timezone: "Asia/Kolkata",
        load_weight_lb: 35000,
        validation_status: "valid",
      },
    });

    renderJourneyPage();
    await selectOriginAndDestination(user);

    await user.click(
      screen.getByRole("button", { name: /Validate & Submit/i })
    );

    expect(
      await screen.findByText("Journey Successfully Configured")
    ).toBeInTheDocument();
    expect(
      screen.getByText("11111111-2222-3333-4444-555555555555")
    ).toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: /Continue to Route Analysis/i })
    );
    expect(
      await screen.findByText("Route Analysis Placeholder")
    ).toBeInTheDocument();
  });

  it("handles location search API errors and journey validation API errors", async () => {
    const user = userEvent.setup();
    vi.mocked(locationService.searchLocations).mockRejectedValueOnce({
      kind: "server",
      status: 503,
      message:
        "Location search is unavailable because HERE_API_KEY is not configured.",
    });

    renderJourneyPage();
    const originInput = screen.getByPlaceholderText("Enter pickup location");
    await user.type(originInput, "Chicago");

    expect(
      await screen.findByText(
        /Location search is unavailable because HERE_API_KEY is not configured/i,
        {},
        { timeout: 3000 }
      )
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Retry Search/i })
    ).toBeInTheDocument();

    await user.clear(originInput);
    await selectOriginAndDestination(user);
    vi.mocked(journeyService.validateJourney).mockRejectedValueOnce({
      kind: "server",
      status: 400,
      message: "Backend rejected departure time.",
    });

    await user.click(
      screen.getByRole("button", { name: /Validate & Submit/i })
    );

    await waitFor(() => {
      expect(
        screen.getByText("Backend rejected departure time.")
      ).toBeInTheDocument();
    });
  });

  it("displays entered truck profile details on the Review Journey card", async () => {
    const user = userEvent.setup();
    renderJourneyPage();
    await selectOriginAndDestination(user);

    await user.click(screen.getByRole("button", { name: /Review Journey/i }));

    expect(await screen.findByText("Review Journey Details")).toBeInTheDocument();
    expect(screen.getByText("Truck Profile")).toBeInTheDocument();
    expect(screen.getByText("Semi-Trailer (Articulated)")).toBeInTheDocument();
    expect(screen.getByText("Loaded")).toBeInTheDocument();
    expect(screen.getByText(/4 m × 2\.5 m × 16 m/)).toBeInTheDocument();
    expect(screen.getByText(/5 axles/)).toBeInTheDocument();
  });

  it("populates truck profile when selecting a saved truck", async () => {
    const user = userEvent.setup();
    vi.mocked(truckProfileService.listSavedTruckProfiles).mockResolvedValueOnce([
      {
        id: "tp-saved-1",
        name: "TN-37-BK-4421 (Volvo FH16)",
        truck_type: "container",
        height_m: 4.2,
        width_m: 2.5,
        length_m: 16.5,
        tare_weight_kg: 14000,
        payload_capacity_kg: 28000,
        actual_payload_kg: 28000,
        gross_weight_kg: null,
        effective_gvw_kg: 42000,
        effective_gvw_lb: 92594,
        axle_count: 6,
        max_axle_load_kg: null,
        is_loaded: true,
        dimensions_specified: true,
      },
    ]);

    renderJourneyPage();
    await selectOriginAndDestination(user);

    const selector = await screen.findByLabelText(/Select Saved Truck/i);
    await waitFor(() => {
      expect(
        screen.getByRole("option", {
          name: /TN-37-BK-4421 \(Volvo FH16\)/i,
        })
      ).toBeInTheDocument();
    });

    await user.selectOptions(selector, "tp-saved-1");
    await user.click(screen.getByRole("button", { name: /Review Journey/i }));

    expect(await screen.findByText("Container Carrier")).toBeInTheDocument();
    expect(screen.getByText(/4\.2 m × 2\.5 m × 16\.5 m/)).toBeInTheDocument();
    expect(screen.getByText(/6 axles/)).toBeInTheDocument();
  });

  it("executes Calculate Safer Routes end-to-end pipeline and opens comparison", async () => {
    const user = userEvent.setup();
    const validatedJourney = {
      journey_id: "e2e-journey-1",
      origin: {
        id: COIMBATORE_SUGGESTION.id,
        name: COIMBATORE_SUGGESTION.title,
        address: COIMBATORE_SUGGESTION.address,
        city: COIMBATORE_SUGGESTION.city,
        state: COIMBATORE_SUGGESTION.state,
        country: COIMBATORE_SUGGESTION.country,
        latitude: COIMBATORE_SUGGESTION.latitude,
        longitude: COIMBATORE_SUGGESTION.longitude,
      },
      destination: {
        id: CHENNAI_SUGGESTION.id,
        name: CHENNAI_SUGGESTION.title,
        address: CHENNAI_SUGGESTION.address,
        city: CHENNAI_SUGGESTION.city,
        state: CHENNAI_SUGGESTION.state,
        country: CHENNAI_SUGGESTION.country,
        latitude: CHENNAI_SUGGESTION.latitude,
        longitude: CHENNAI_SUGGESTION.longitude,
      },
      departure_datetime: "2026-12-20T08:00:00+05:30",
      departure_timezone: "Asia/Kolkata",
      load_weight_lb: 44092,
      validation_status: "valid" as const,
    };

    vi.mocked(journeyService.validateJourney).mockResolvedValueOnce({
      success: true,
      message: "Journey details validated successfully.",
      next_step: "route_generation",
      journey: validatedJourney,
    });
    vi.mocked(routeService.generateRoutes).mockResolvedValueOnce({
      success: true,
      journey_id: "e2e-journey-1",
      routes: [],
      alternatives_count: 0,
      alternatives_notice: null,
      comparison: {
        shortest_route_id: null,
        fastest_route_id: null,
        preliminary_recommended_route_id: null,
        scoring_method: "safety_first",
      },
      truck_notice: "Standard road routing",
    });
    vi.mocked(weatherService.analyzeWeatherAndRisk).mockResolvedValueOnce({
      success: true,
      journey_id: "e2e-journey-1",
      interval_miles: 25,
      load_weight_lb: 44092,
      routes: [],
      recommendation: {
        recommended_route_id: null,
        route_name: null,
        recommendation_status: "NO_SUITABLE_ROUTE",
        no_suitable_route: true,
        confidence: "LOW",
        data_coverage: "UNKNOWN",
        reason: "No candidate routes returned.",
        selection_reasons: [],
        rejected_routes: [],
        ranked_routes: [],
        ranking_criteria: [],
      },
      attribution: "Weather data by Open-Meteo.com",
      heatmap_hours: [],
    });

    renderJourneyPage();
    await selectOriginAndDestination(user);
    await user.click(
      screen.getByRole("button", { name: /Calculate Safer Routes/i })
    );

    expect(
      await screen.findByText("Weather Comparison Placeholder")
    ).toBeInTheDocument();
    expect(journeyService.validateJourney).toHaveBeenCalledTimes(1);
    expect(routeService.generateRoutes).toHaveBeenCalledTimes(1);
    expect(weatherService.analyzeWeatherAndRisk).toHaveBeenCalledTimes(1);
  });
});
