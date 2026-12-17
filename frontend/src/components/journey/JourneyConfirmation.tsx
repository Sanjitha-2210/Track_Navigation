import { ArrowRight, CheckCircle2, Edit3 } from "lucide-react";
import { useNavigate } from "react-router-dom";
import type { ValidatedJourney } from "../../types/journey";
import { Button } from "../common/Button";
import { Card } from "../common/Card";
import { StatusBadge } from "../common/StatusBadge";
import { TruckProfileSummaryCard } from "./TruckProfileSummaryCard";

export interface JourneyConfirmationProps {
  journey: ValidatedJourney;
  onEdit: () => void;
}

export function JourneyConfirmation({
  journey,
  onEdit,
}: JourneyConfirmationProps) {
  const navigate = useNavigate();

  return (
    <Card padding="lg" className="space-y-6 border-[#16A36A]/40">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <div
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#16A36A]/15 text-[#117A4F]"
            aria-hidden="true"
          >
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <div>
            <h2 className="font-display text-xl font-extrabold text-[#101B2D]">
              Journey Successfully Configured
            </h2>
            <p className="mt-0.5 text-sm text-[#475569]">
              Your journey details are validated and ready for route
              intelligence.
            </p>
          </div>
        </div>

        <StatusBadge label="Validated" tone="success" dot />
      </div>

      <div className="rounded-xl border border-[#E2E8F0] bg-[#101B2D] px-4 py-3 text-white">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#94A3B8]">
          Journey Reference ID
        </p>
        <p className="mt-0.5 font-mono text-sm font-bold text-[#36C5F0]">
          {journey.journey_id}
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
            Origin
          </p>
          <p className="mt-1 text-sm font-bold text-[#101B2D]">
            {journey.origin.name}
          </p>
          <p className="font-mono text-xs text-[#475569]">
            {journey.origin.latitude.toFixed(4)},{" "}
            {journey.origin.longitude.toFixed(4)}
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
            Destination
          </p>
          <p className="mt-1 text-sm font-bold text-[#101B2D]">
            {journey.destination.name}
          </p>
          <p className="font-mono text-xs text-[#475569]">
            {journey.destination.latitude.toFixed(4)},{" "}
            {journey.destination.longitude.toFixed(4)}
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
            Departure
          </p>
          <p className="mt-1 text-sm font-bold text-[#101B2D]">
            {journey.departure_datetime}
          </p>
          <p className="text-xs text-[#475569]">
            Timezone: {journey.departure_timezone}
          </p>
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
            Truck Load
          </p>
          <p className="mt-1 text-sm font-bold text-[#101B2D]">
            {journey.load_weight_lb.toLocaleString("en-US")} lb
          </p>
        </div>

        {journey.truck_profile ? (
          <TruckProfileSummaryCard truckProfile={journey.truck_profile} />
        ) : null}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E8F0] pt-4">
        <Button
          variant="outline"
          size="md"
          onClick={onEdit}
          leftIcon={<Edit3 className="h-4 w-4" />}
        >
          Modify Journey
        </Button>

        <Button
          variant="secondary"
          size="md"
          onClick={() =>
            navigate("/route-analysis", { state: { validatedJourney: journey } })
          }
          rightIcon={<ArrowRight className="h-4 w-4" />}
        >
          Continue to Route Analysis
        </Button>
      </div>
    </Card>
  );
}
