import { ArrowRight, Truck } from "lucide-react";
import type { RiskLevel, SampleJourneyActivity } from "../../types/dashboard";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge, type BadgeTone } from "../common/StatusBadge";

export interface RecentActivityCardProps {
  activities: SampleJourneyActivity[];
}

const RISK_TONE_MAP: Record<RiskLevel, BadgeTone> = {
  Low: "success",
  Moderate: "warning",
  High: "danger",
  Severe: "danger",
  "No Travel": "danger",
};

export function RecentActivityCard({ activities }: RecentActivityCardProps) {
  return (
    <Card padding="lg" className="flex flex-col gap-4">
      <SectionHeader
        title="Recent Corridor Activity"
        subtitle="Illustrative sample freight corridors demonstrating risk classification."
        badge={<StatusBadge label="Sample Data" tone="neutral" />}
      />

      <ul className="divide-y divide-[#E2E8F0]">
        {activities.map((item) => (
          <li
            key={item.id}
            className="flex flex-col justify-between gap-3 py-3.5 first:pt-1 last:pb-1 sm:flex-row sm:items-center"
          >
            <div className="flex items-start gap-3 min-w-0">
              <div
                className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#101B2D]/6 text-[#263B53]"
                aria-hidden="true"
              >
                <Truck className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="flex items-center gap-1.5 text-sm font-semibold text-[#101B2D]">
                  <span className="truncate">{item.corridor}</span>
                  <ArrowRight
                    className="h-3.5 w-3.5 shrink-0 text-[#64748B]"
                    aria-hidden="true"
                  />
                </p>
                <p className="mt-0.5 text-xs text-[#64748B]">
                  {item.statusNote}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 sm:justify-end">
              <div className="text-left sm:text-right">
                <p className="text-xs font-semibold text-[#263B53]">
                  {item.distance} · {item.eta}
                </p>
                <p className="text-[11px] text-[#64748B]">
                  Load: {item.loadWeight}
                </p>
              </div>
              <StatusBadge
                label={`${item.riskLevel} Risk`}
                tone={RISK_TONE_MAP[item.riskLevel]}
                dot
              />
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
