import { ShieldCheck } from "lucide-react";
import type { AnalyzedRoute, RiskLevel, RouteSafetyRecommendation } from "../../types/weather";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge, type BadgeTone } from "../common/StatusBadge";

export interface RouteSafetyComparisonProps {
  routes: AnalyzedRoute[];
  recommendation: RouteSafetyRecommendation;
  activeRouteId: string | null;
  onSelectRoute: (routeId: string) => void;
}

const RISK_TONE: Record<RiskLevel, BadgeTone> = {
  Low: "success",
  Moderate: "warning",
  High: "danger",
  Severe: "danger",
  "No Travel": "danger",
};

export function RouteSafetyComparison({
  routes,
  recommendation,
  activeRouteId,
  onSelectRoute,
}: RouteSafetyComparisonProps) {
  return (
    <Card padding="lg" className="space-y-4">
      <SectionHeader
        title="Safety-First Route Ranking"
        subtitle="Ranked by eligibility, severe-risk miles, high-risk miles, average risk, and travel time."
      />

      <div className="rounded-xl border border-[#16A36A]/35 bg-[#16A36A]/8 p-3.5 text-xs">
        <div className="flex items-center gap-2 font-bold text-[#117A4F]">
          <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Safest Recommended: {recommendation.route_name}</span>
        </div>
        <p className="mt-1 text-[#263B53]">{recommendation.reason}</p>
      </div>

      <div className="space-y-3">
        {routes.map((route) => {
          const isActive = route.route_id === activeRouteId;
          const rs = route.risk_summary;
          return (
            <button
              key={route.route_id}
              type="button"
              onClick={() => onSelectRoute(route.route_id)}
              className={`w-full rounded-xl border p-4 text-left transition-all cursor-pointer ${
                isActive
                  ? "border-[#101B2D] bg-white ring-2 ring-[#36C5F0]/50 shadow-xs"
                  : "border-[#E2E8F0] bg-[#F8FAFC] hover:border-[#94A3B8]"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-display text-sm font-extrabold text-[#101B2D]">
                  {route.route_name}
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {route.is_recommended_safe_route ? (
                    <StatusBadge label="Safest Pick" tone="success" />
                  ) : null}
                  <StatusBadge
                    label={`${rs.overall_risk_level} Risk`}
                    tone={RISK_TONE[rs.overall_risk_level]}
                    dot
                  />
                </div>
              </div>

              <div className="mt-2.5 grid grid-cols-3 gap-2 text-xs">
                <div>
                  <p className="text-[11px] text-[#64748B]">Avg Score</p>
                  <p className="font-bold text-[#101B2D]">
                    {rs.average_risk_score}/100
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-[#64748B]">Severe / High</p>
                  <p className="font-bold text-[#101B2D]">
                    {rs.severe_risk_miles} / {rs.high_risk_miles} mi
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-[#64748B]">Duration</p>
                  <p className="font-bold text-[#101B2D]">
                    {route.duration_formatted}
                  </p>
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </Card>
  );
}
