import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PlanJourneyPage } from "../PlanJourneyPage";
import * as locationService from "../../services/locationService";
import * as journeyService from "../../services/journeyService";

vi.mock("../../services/locationService");
vi.mock("../../services/journeyService");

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
  });

  it("renders header, 4-step progress, and disables submission initially", () => {
    renderJourneyPage();
    expect(screen.getByText("Plan Your Journey")).toBeInTheDocument();
    expect(screen.getByText("Journey Details")).toBeInTheDocument();
    expect(screen.getByText("Route Options")).toBeInTheDocument();
    expect(screen.getByText("Weather Analysis")).toBeInTheDocument();
    expect(screen.getByText("Risk Assessment")).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: /Validate & Submit/i })
    ).toBeDisabled();
    expect(
      screen.getByRole("button", { name: /Review Journey/i })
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

  it("validates past departure date and invalid load weight", async () => {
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

    // Zero load weight
    const weightInput = screen.getByLabelText("Cargo / Load Weight (lb)");
    await user.clear(weightInput);
    await user.type(weightInput, "0");

    expect(
      screen.getByText(
        "Load weight must be a positive number greater than 0 lb."
      )
    ).toBeInTheDocument();
    expect(submitBtn).toBeDisabled();

    // Quick preset restores valid weight
    await user.click(screen.getByRole("button", { name: "40,000 lb" }));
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
});
