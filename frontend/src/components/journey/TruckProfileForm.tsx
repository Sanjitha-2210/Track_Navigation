import { Truck } from "lucide-react";
import type { TruckProfileInput, TruckType } from "../../types/journey";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";

export interface TruckProfileFormProps {
  profile: TruckProfileInput;
  onChange: (next: TruckProfileInput) => void;
  error?: string;
}

export const TRUCK_TYPE_OPTIONS: { value: TruckType; label: string }[] = [
  { value: "semi_trailer", label: "Semi-Trailer (Articulated)" },
  { value: "multi_axle_heavy", label: "Multi-Axle Heavy Truck" },
  { value: "rigid_3_axle", label: "Rigid 3-Axle Truck" },
  { value: "rigid_2_axle", label: "Rigid 2-Axle Truck" },
  { value: "container", label: "Container Carrier" },
  { value: "tanker", label: "Tanker Truck" },
  { value: "custom", label: "Custom Configuration" },
];

export function getTruckTypeLabel(truckType: TruckType): string {
  return (
    TRUCK_TYPE_OPTIONS.find((option) => option.value === truckType)?.label ??
    truckType
  );
}

export function TruckProfileForm({
  profile,
  onChange,
  error,
}: TruckProfileFormProps) {
  const effectiveGvwKg = profile.is_loaded
    ? profile.tare_weight_kg + profile.actual_payload_kg
    : profile.tare_weight_kg;
  const effectiveGvwLb = Math.round(effectiveGvwKg / 0.45359237);

  const updateNum = (field: keyof TruckProfileInput, raw: string) => {
    const val = Number(raw);
    onChange({
      ...profile,
      [field]: Number.isFinite(val) ? val : 0,
    });
  };

  return (
    <Card padding="lg" className="space-y-4">
      <SectionHeader
        title="Truck Profile & Dimensions"
        subtitle="Used for bridge clearance, road weight, width, length, and axle restriction checks."
        badge={
          <span className="inline-flex items-center gap-1 rounded-full bg-[#101B2D]/8 px-2.5 py-1 text-xs font-semibold text-[#101B2D]">
            <Truck className="h-3.5 w-3.5" aria-hidden="true" />
            Effective GVW: {effectiveGvwKg.toLocaleString("en-US")} kg ({effectiveGvwLb.toLocaleString("en-US")} lb)
          </span>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <label
            htmlFor="truck-type"
            className="mb-1 block text-xs font-semibold text-[#263B53]"
          >
            Truck Type
          </label>
          <select
            id="truck-type"
            value={profile.truck_type}
            onChange={(e) =>
              onChange({ ...profile, truck_type: e.target.value as TruckType })
            }
            className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#101B2D] focus:border-[#0E6E91] focus:outline-none"
          >
            {TRUCK_TYPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="truck-height"
            className="mb-1 block text-xs font-semibold text-[#263B53]"
          >
            Height (m)
          </label>
          <input
            id="truck-height"
            type="number"
            step="0.1"
            min="1"
            max="6.5"
            value={profile.height_m}
            onChange={(e) => updateNum("height_m", e.target.value)}
            className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#101B2D] focus:border-[#0E6E91] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="truck-width"
            className="mb-1 block text-xs font-semibold text-[#263B53]"
          >
            Width (m)
          </label>
          <input
            id="truck-width"
            type="number"
            step="0.1"
            min="1"
            max="4.5"
            value={profile.width_m}
            onChange={(e) => updateNum("width_m", e.target.value)}
            className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#101B2D] focus:border-[#0E6E91] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="truck-length"
            className="mb-1 block text-xs font-semibold text-[#263B53]"
          >
            Length (m)
          </label>
          <input
            id="truck-length"
            type="number"
            step="0.5"
            min="2"
            max="30"
            value={profile.length_m}
            onChange={(e) => updateNum("length_m", e.target.value)}
            className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#101B2D] focus:border-[#0E6E91] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="truck-tare"
            className="mb-1 block text-xs font-semibold text-[#263B53]"
          >
            Tare Weight (kg)
          </label>
          <input
            id="truck-tare"
            type="number"
            step="100"
            min="500"
            value={profile.tare_weight_kg}
            onChange={(e) => updateNum("tare_weight_kg", e.target.value)}
            className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#101B2D] focus:border-[#0E6E91] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="truck-capacity"
            className="mb-1 block text-xs font-semibold text-[#263B53]"
          >
            Payload Capacity (kg)
          </label>
          <input
            id="truck-capacity"
            type="number"
            step="100"
            min="0"
            value={profile.payload_capacity_kg}
            onChange={(e) => updateNum("payload_capacity_kg", e.target.value)}
            className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#101B2D] focus:border-[#0E6E91] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="truck-payload"
            className="mb-1 block text-xs font-semibold text-[#263B53]"
          >
            Actual Payload (kg)
          </label>
          <input
            id="truck-payload"
            type="number"
            step="100"
            min="0"
            disabled={!profile.is_loaded}
            value={profile.is_loaded ? profile.actual_payload_kg : 0}
            onChange={(e) => updateNum("actual_payload_kg", e.target.value)}
            className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#101B2D] disabled:bg-[#F1F5F9] disabled:text-[#64748B] focus:border-[#0E6E91] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="truck-axles"
            className="mb-1 block text-xs font-semibold text-[#263B53]"
          >
            Axle Count
          </label>
          <input
            id="truck-axles"
            type="number"
            min="2"
            max="12"
            value={profile.axle_count}
            onChange={(e) => updateNum("axle_count", e.target.value)}
            className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#101B2D] focus:border-[#0E6E91] focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="truck-axle-load"
            className="mb-1 block text-xs font-semibold text-[#263B53]"
          >
            Max Axle Load (kg, optional)
          </label>
          <input
            id="truck-axle-load"
            type="number"
            step="100"
            min="0"
            placeholder="Optional"
            value={profile.max_axle_load_kg ?? ""}
            onChange={(e) => {
              const val = e.target.value.trim();
              onChange({
                ...profile,
                max_axle_load_kg: val === "" ? null : Number(val),
              });
            }}
            className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#101B2D] focus:border-[#0E6E91] focus:outline-none"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5">
        <span className="text-xs font-semibold text-[#263B53]">Load State</span>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => onChange({ ...profile, is_loaded: true })}
            className={`rounded-lg px-3 py-1 text-xs font-semibold cursor-pointer ${
              profile.is_loaded
                ? "bg-[#101B2D] text-white"
                : "bg-white text-[#475569] border border-[#CBD5E1]"
            }`}
          >
            Loaded
          </button>
          <button
            type="button"
            onClick={() =>
              onChange({ ...profile, is_loaded: false, actual_payload_kg: 0 })
            }
            className={`rounded-lg px-3 py-1 text-xs font-semibold cursor-pointer ${
              !profile.is_loaded
                ? "bg-[#101B2D] text-white"
                : "bg-white text-[#475569] border border-[#CBD5E1]"
            }`}
          >
            Unloaded (Tare Only)
          </button>
        </div>
      </div>

      {error ? <p className="text-xs font-medium text-[#E24B4B]">{error}</p> : null}
    </Card>
  );
}
