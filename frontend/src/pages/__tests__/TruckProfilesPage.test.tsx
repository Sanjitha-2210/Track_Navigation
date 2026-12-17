import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as truckProfileService from "../../services/truckProfileService";
import type { SavedTruckProfile } from "../../types/journey";
import { TruckProfilesPage } from "../TruckProfilesPage";

vi.mock("../../services/truckProfileService");

const SAMPLE_TRUCK: SavedTruckProfile = {
  id: "tp-1",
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
};

describe("TruckProfilesPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("loads saved truck profiles and supports create, edit, and delete", async () => {
    const user = userEvent.setup();
    vi.mocked(truckProfileService.listSavedTruckProfiles).mockResolvedValueOnce([
      SAMPLE_TRUCK,
    ]);
    vi.mocked(truckProfileService.createSavedTruckProfile).mockResolvedValueOnce({
      ...SAMPLE_TRUCK,
      id: "tp-2",
      name: "TN-38-CX-1109 (Tata Prima)",
      truck_type: "rigid_3_axle",
      effective_gvw_kg: 25000,
      is_loaded: false,
    });
    vi.mocked(truckProfileService.updateSavedTruckProfile).mockResolvedValueOnce({
      ...SAMPLE_TRUCK,
      name: "TN-37-BK-4421 (Updated)",
    });
    vi.mocked(truckProfileService.deleteSavedTruckProfile).mockResolvedValueOnce(
      undefined
    );

    render(
      <MemoryRouter>
        <TruckProfilesPage />
      </MemoryRouter>
    );

    expect(
      await screen.findByText("TN-37-BK-4421 (Volvo FH16)")
    ).toBeInTheDocument();
    expect(screen.getByText(/H: 4.2 m/)).toBeInTheDocument();
    expect(screen.getByText(/GVW: 42 t/)).toBeInTheDocument();

    // Create new truck profile
    await user.type(
      screen.getByLabelText(/Registration ID \(Number Plate \/ Model\)/i),
      "TN-38-CX-1109 (Tata Prima)"
    );
    await user.click(screen.getByRole("button", { name: /Save Truck Profile/i }));

    expect(
      await screen.findByText("TN-38-CX-1109 (Tata Prima)")
    ).toBeInTheDocument();

    // Edit first truck profile
    const editButtons = screen.getAllByRole("button", { name: /Edit/i });
    await user.click(editButtons[1]);
    const nameInput = screen.getByLabelText(
      /Registration ID \(Number Plate \/ Model\)/i
    );
    await user.clear(nameInput);
    await user.type(nameInput, "TN-37-BK-4421 (Updated)");
    await user.click(
      screen.getByRole("button", { name: /Update Truck Profile/i })
    );

    expect(
      await screen.findByText("TN-37-BK-4421 (Updated)")
    ).toBeInTheDocument();

    // Delete first listed truck
    const deleteButtons = screen.getAllByRole("button", { name: /Delete/i });
    await user.click(deleteButtons[0]);

    await waitFor(() => {
      expect(
        screen.queryByText("TN-38-CX-1109 (Tata Prima)")
      ).not.toBeInTheDocument();
    });
  });
});
