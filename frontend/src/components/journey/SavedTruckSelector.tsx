import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Truck } from "lucide-react";
import { listSavedTruckProfiles } from "../../services/truckProfileService";
import type { SavedTruckProfile, TruckProfileInput } from "../../types/journey";
import { Card } from "../common/Card";
import { StatusBadge } from "../common/StatusBadge";

export interface SavedTruckSelectorProps {
  selectedTruckId: string;
  onSelectTruck: (profileId: string, profile?: TruckProfileInput) => void;
  embedded?: boolean;
}

function toTruckProfileInput(tp: SavedTruckProfile): TruckProfileInput {
  return {
    truck_type: tp.truck_type,
    height_m: tp.height_m ?? 4.0,
    width_m: tp.width_m ?? 2.5,
    length_m: tp.length_m ?? 16.0,
    tare_weight_kg: tp.tare_weight_kg ?? 8000,
    payload_capacity_kg: tp.payload_capacity_kg ?? 22000,
    actual_payload_kg: tp.actual_payload_kg ?? 0,
    gross_weight_kg: tp.gross_weight_kg ?? undefined,
    axle_count: tp.axle_count ?? 5,
    max_axle_load_kg: tp.max_axle_load_kg ?? null,
    is_loaded: tp.is_loaded,
  };
}

function formatTonnesValue(kg: number): string {
  const tonnes = kg / 1000;
  return Number.isInteger(tonnes) ? `${tonnes}t` : `${tonnes.toFixed(1)}t`;
}

export function SavedTruckSelector({
  selectedTruckId,
  onSelectTruck,
  embedded = false,
}: SavedTruckSelectorProps) {
  const [savedTrucks, setSavedTrucks] = useState<SavedTruckProfile[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let active = true;
    listSavedTruckProfiles()
      .then((items) => {
        if (!active) return;
        setSavedTrucks(items);
        if (!selectedTruckId && items.length > 0) {
          onSelectTruck(items[0].id, toTruckProfileInput(items[0]));
        }
      })
      .catch(() => {
        if (active) setSavedTrucks([]);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const selectedTruck = savedTrucks.find((t) => t.id === selectedTruckId);

  const handleChange = (profileId: string) => {
    if (!profileId) {
      onSelectTruck("");
      return;
    }
    const found = savedTrucks.find((t) => t.id === profileId);
    if (found) {
      onSelectTruck(found.id, toTruckProfileInput(found));
    }
  };

  const content = (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label
          htmlFor="select-saved-truck"
          className="flex items-center gap-2 text-xs font-semibold text-[#334155]"
        >
          <Truck className="h-3.5 w-3.5 text-[#0284C7]" aria-hidden="true" />
          Select Saved Truck *
        </label>
        <Link
          to="/truck-profiles"
          className="text-xs font-semibold text-[#0284C7] hover:underline"
        >
          Manage Fleet Trucks →
        </Link>
      </div>

      <select
        id="select-saved-truck"
        value={selectedTruckId}
        disabled={isLoading}
        onChange={(e) => handleChange(e.target.value)}
        className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2.5 text-sm font-medium text-[#101B2D] focus:border-[#36C5F0] focus:outline-none disabled:bg-slate-100"
      >
        {savedTrucks.length === 0 ? (
          <option value="">
            {isLoading
              ? "Loading saved trucks..."
              : "Default Truck Profile (no saved trucks yet — add in Truck Profiles)"}
          </option>
        ) : null}
        {savedTrucks.map((tp) => (
          <option key={tp.id} value={tp.id}>
            {tp.name} — {tp.height_m ?? "—"}m H,{" "}
            {formatTonnesValue(tp.effective_gvw_kg)} GVW
          </option>
        ))}
      </select>

      {selectedTruck ? (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs">
          <StatusBadge
            label={selectedTruck.is_loaded ? "Loaded" : "Unloaded"}
            tone={selectedTruck.is_loaded ? "success" : "neutral"}
          />
          <span className="font-mono text-[#1E293B]">
            H: {selectedTruck.height_m ?? "—"}m · W:{" "}
            {selectedTruck.width_m ?? "—"}m · L:{" "}
            {selectedTruck.length_m ?? "—"}m ·{" "}
            {selectedTruck.axle_count ?? "—"} Axles · GVW:{" "}
            {formatTonnesValue(selectedTruck.effective_gvw_kg)}
          </span>
        </div>
      ) : null}
    </div>
  );

  if (embedded) {
    return content;
  }

  return <Card padding="lg">{content}</Card>;
}
