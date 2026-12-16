import type { ReactNode } from "react";
import type { SampleStat } from "../../types/dashboard";
import { Card } from "../common/Card";
import { StatusBadge } from "../common/StatusBadge";

export interface StatCardProps {
  stat: SampleStat;
  icon: ReactNode;
}

const ICON_TONE_CLASSES: Record<SampleStat["tone"], string> = {
  navy: "bg-[#101B2D]/8 text-[#101B2D]",
  cyan: "bg-[#36C5F0]/15 text-[#0E6E91]",
  warning: "bg-[#F2A93B]/15 text-[#9A610A]",
  success: "bg-[#16A36A]/12 text-[#117A4F]",
};

export function StatCard({ stat, icon }: StatCardProps) {
  return (
    <Card padding="md" className="flex flex-col justify-between gap-3">
      <div className="flex items-start justify-between gap-2">
        <div
          className={`flex h-10 w-10 items-center justify-center rounded-lg ${ICON_TONE_CLASSES[stat.tone]}`}
          aria-hidden="true"
        >
          {icon}
        </div>
        <StatusBadge label="Sample" tone="neutral" />
      </div>

      <div>
        <p className="font-display text-2xl font-extrabold tracking-tight text-[#101B2D]">
          {stat.value}
        </p>
        <p className="mt-0.5 text-sm font-semibold text-[#263B53]">
          {stat.label}
        </p>
        <p className="mt-1 text-xs text-[#64748B]">{stat.sublabel}</p>
      </div>
    </Card>
  );
}
