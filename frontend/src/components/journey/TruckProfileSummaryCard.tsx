import { Truck } from "lucide-react";
import type {
  NormalizedTruckProfile,
  TruckProfileInput,
} from "../../types/journey";
import { StatusBadge } from "../common/StatusBadge";
import { getTruckTypeLabel } from "./TruckProfileForm";

export interface TruckProfileSummaryCardProps {
  truckProfile: TruckProfileInput | NormalizedTruckProfile;
}

function formatMetric(value: number | null | undefined, unit: string): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "Not specified";
  }
  return `${value.toLocaleString("en-US")} ${unit}`;
}

export function TruckProfileSummaryCard({
  truckProfile,
}: TruckProfileSummaryCardProps) {
  const effectiveGvwKg =
    "effective_gvw_kg" in truckProfile
      ? truckProfile.effective_gvw_kg
      : truckProfile.gross_weight_kg ??
        (truckProfile.is_loaded
          ? truckProfile.tare_weight_kg + truckProfile.actual_payload_kg
          : truckProfile.tare_weight_kg);

  return (
    <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 sm:col-span-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Truck className="h-4 w-4 text-[#263B53]" aria-hidden="true" />
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
            Truck Profile
          </p>
        </div>
        <StatusBadge
          label={truckProfile.is_loaded ? "Loaded" : "Unloaded"}
          tone={truckProfile.is_loaded ? "info" : "neutral"}
        />
      </div>

      <p className="mt-1.5 text-sm font-bold text-[#101B2D]">
        {getTruckTypeLabel(truckProfile.truck_type)}
      </p>

      <div className="mt-3 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
        <div>
          <p className="text-[#64748B]">Dimensions (H × W × L)</p>
          <p className="mt-0.5 font-mono font-semibold text-[#101B2D]">
            {truckProfile.height_m ?? "—"} m × {truckProfile.width_m ?? "—"} m ×{" "}
            {truckProfile.length_m ?? "—"} m
          </p>
        </div>
        <div>
          <p className="text-[#64748B]">Effective GVW</p>
          <p className="mt-0.5 font-mono font-semibold text-[#101B2D]">
            {formatMetric(effectiveGvwKg, "kg")}
          </p>
        </div>
        <div>
          <p className="text-[#64748B]">Tare / Payload</p>
          <p className="mt-0.5 font-mono font-semibold text-[#101B2D]">
            {formatMetric(truckProfile.tare_weight_kg, "kg")} /{" "}
            {truckProfile.is_loaded
              ? formatMetric(truckProfile.actual_payload_kg, "kg")
              : "0 kg"}
          </p>
        </div>
        <div>
          <p className="text-[#64748B]">Axles / Max Axle Load</p>
          <p className="mt-0.5 font-mono font-semibold text-[#101B2D]">
            {truckProfile.axle_count ?? "—"} axles
            {truckProfile.max_axle_load_kg
              ? ` · ${truckProfile.max_axle_load_kg.toLocaleString("en-US")} kg`
              : ""}
          </p>
        </div>
      </div>

      <p className="mt-2.5 text-xs text-[#475569]">
        Used for Module 05 road restriction & clearance checks (height, weight,
        width, length, axle, and HGV access).
      </p>
    </div>
  );
}
