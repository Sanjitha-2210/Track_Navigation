import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert } from "lucide-react";
import type { RestrictionStatus, RouteRestrictionEvaluation } from "../../types/weather";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge, type BadgeTone } from "../common/StatusBadge";

export interface RouteRestrictionsCardProps {
  restrictions: RouteRestrictionEvaluation;
}

const STATUS_TONE: Record<RestrictionStatus, BadgeTone> = {
  VIOLATION: "danger",
  WARNING: "warning",
  COMPATIBLE: "success",
  UNKNOWN: "neutral",
};

export function RouteRestrictionsCard({ restrictions }: RouteRestrictionsCardProps) {
  return (
    <Card padding="lg" className="space-y-4">
      <SectionHeader
        title={`Truck Road Restrictions — ${restrictions.route_name}`}
        subtitle={restrictions.coverage_notice}
        badge={
          <StatusBadge
            label={`${restrictions.status} (${restrictions.data_coverage})`}
            tone={STATUS_TONE[restrictions.status]}
          />
        }
      />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Violations</p>
          <p className="text-base font-bold text-[#991B1B]">{restrictions.violation_count}</p>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Warnings</p>
          <p className="text-base font-bold text-[#B45309]">{restrictions.warning_count}</p>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Compatible Checks</p>
          <p className="text-base font-bold text-[#117A4F]">{restrictions.compatible_count}</p>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Unknown / Untagged</p>
          <p className="text-base font-bold text-[#475569]">{restrictions.unknown_count}</p>
        </div>
      </div>

      {restrictions.findings.length > 0 ? (
        <ul className="space-y-2">
          {restrictions.findings.map((f, idx) => (
            <li
              key={`${f.source_id}-${f.restriction_type}-${idx}`}
              className={`flex items-start gap-2.5 rounded-xl border p-3 text-xs ${
                f.status === "VIOLATION"
                  ? "border-[#E24B4B]/40 bg-[#E24B4B]/8 text-[#7F1D1D]"
                  : f.status === "WARNING"
                  ? "border-[#F2A93B]/40 bg-[#F2A93B]/10 text-[#78350F]"
                  : f.status === "COMPATIBLE"
                  ? "border-[#16A36A]/30 bg-[#16A36A]/5 text-[#14532D]"
                  : "border-[#CBD5E1] bg-[#F8FAFC] text-[#334155]"
              }`}
            >
              {f.status === "VIOLATION" ? (
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" />
              ) : f.status === "WARNING" ? (
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" />
              ) : f.status === "COMPATIBLE" ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#16A36A]" />
              ) : (
                <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#64748B]" />
              )}
              <div className="space-y-0.5">
                <p className="font-semibold">
                  {f.restriction_type.replace(/_/g, " ")} — {f.road_name}
                </p>
                <p>{f.message}</p>
                <p className="text-[11px] opacity-75">
                  Source: {f.source_id} · {f.attribution}
                </p>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-xs text-[#64748B]">
          No tagged road restrictions matched along this corridor. Coverage is{" "}
          <strong>{restrictions.data_coverage}</strong> ({restrictions.attribution}).
        </p>
      )}
    </Card>
  );
}
