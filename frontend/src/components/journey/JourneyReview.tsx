import { CheckCircle2, Edit3, Loader2 } from "lucide-react";
import type { TruckProfileInput } from "../../types/journey";
import type { SelectedLocation } from "../../types/location";
import { Button } from "../common/Button";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge } from "../common/StatusBadge";
import { TruckProfileSummaryCard } from "./TruckProfileSummaryCard";

export interface JourneyReviewProps {
  origin: SelectedLocation;
  destination: SelectedLocation;
  departureDate: string;
  departureTime: string;
  timezone: string;
  loadWeightLb: number;
  truckProfile?: TruckProfileInput;
  isSubmitting: boolean;
  isFormValid: boolean;
  onEdit: () => void;
  onSubmit: () => void;
}

export function JourneyReview({
  origin,
  destination,
  departureDate,
  departureTime,
  timezone,
  loadWeightLb,
  truckProfile,
  isSubmitting,
  isFormValid,
  onEdit,
  onSubmit,
}: JourneyReviewProps) {
  return (
    <Card padding="lg" className="space-y-5 border-[#36C5F0]/50">
      <SectionHeader
        title="Review Journey Details"
        subtitle="Verify coordinates, departure window, and truck load before backend validation."
        badge={<StatusBadge label="Ready to Validate" tone="info" />}
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
            Origin
          </p>
          <p className="mt-1 text-sm font-bold text-[#101B2D]">{origin.name}</p>
          <p className="text-xs text-[#475569]">
            {[origin.city, origin.state, origin.country].filter(Boolean).join(", ") ||
              origin.address}
          </p>
          <p className="mt-2 font-mono text-xs text-[#263B53]">
            {origin.latitude.toFixed(4)}, {origin.longitude.toFixed(4)}
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
            Destination
          </p>
          <p className="mt-1 text-sm font-bold text-[#101B2D]">
            {destination.name}
          </p>
          <p className="text-xs text-[#475569]">
            {[destination.city, destination.state, destination.country]
              .filter(Boolean)
              .join(", ") || destination.address}
          </p>
          <p className="mt-2 font-mono text-xs text-[#263B53]">
            {destination.latitude.toFixed(4)}, {destination.longitude.toFixed(4)}
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
            Departure
          </p>
          <p className="mt-1 text-sm font-bold text-[#101B2D]">
            {departureDate} at {departureTime}
          </p>
          <p className="mt-0.5 text-xs text-[#475569]">Timezone: {timezone}</p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
            Truck Load
          </p>
          <p className="mt-1 text-sm font-bold text-[#101B2D]">
            {loadWeightLb.toLocaleString("en-US")} lb
          </p>
          <p className="mt-0.5 text-xs text-[#475569]">
            Preserved for load-aware weather risk analysis
          </p>
        </div>

        {truckProfile ? (
          <TruckProfileSummaryCard truckProfile={truckProfile} />
        ) : null}
      </div>

      <div className="flex flex-wrap items-center justify-end gap-3 border-t border-[#E2E8F0] pt-4">
        <Button
          variant="outline"
          size="md"
          onClick={onEdit}
          disabled={isSubmitting}
          leftIcon={<Edit3 className="h-4 w-4" />}
        >
          Edit Journey
        </Button>

        <Button
          variant="secondary"
          size="md"
          onClick={onSubmit}
          disabled={!isFormValid || isSubmitting}
          leftIcon={
            isSubmitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <CheckCircle2 className="h-4 w-4" />
            )
          }
        >
          {isSubmitting ? "Validating..." : "Validate & Submit Journey"}
        </Button>
      </div>
    </Card>
  );
}
