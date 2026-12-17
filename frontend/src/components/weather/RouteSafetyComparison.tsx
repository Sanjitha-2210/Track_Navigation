import { AlertTriangle, ShieldCheck } from "lucide-react";
import type {
  AnalyzedRoute,
  RestrictionStatus,
  RiskLevel,
  RouteSafetyRecommendation,
} from "../../types/weather";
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

const RESTRICTION_TONE: Record<RestrictionStatus, BadgeTone> = {
  COMPATIBLE: "success",
  WARNING: "warning",
  VIOLATION: "danger",
  UNKNOWN: "neutral",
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

      {recommendation.no_suitable_route || !recommendation.recommended_route_id ? (
        <div className="rounded-xl border border-[#E24B4B]/40 bg-[#E24B4B]/10 p-3.5 text-xs space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 font-bold text-[#991B1B]">
            <span className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>No Suitable Route Found</span>
            </span>
            {recommendation.confidence ? (
              <StatusBadge label={`Confidence: ${recommendation.confidence}`} tone="danger" />
            ) : null}
          </div>
          <p className="text-[#263B53]">{recommendation.reason}</p>
        </div>
      ) : (
        <div className="rounded-xl border border-[#16A36A]/35 bg-[#16A36A]/8 p-3.5 text-xs space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 font-bold text-[#117A4F]">
            <span className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Safest Recommended: {recommendation.route_name}</span>
            </span>
            <div className="flex flex-wrap gap-1.5">
              {recommendation.confidence ? (
                <StatusBadge
                  label={`Confidence: ${recommendation.confidence}`}
                  tone={
                    recommendation.confidence === "HIGH"
                      ? "success"
                      : recommendation.confidence === "MEDIUM"
                      ? "warning"
                      : "neutral"
                  }
                />
              ) : null}
              {recommendation.data_coverage ? (
                <StatusBadge
                  label={`Coverage: ${recommendation.data_coverage}`}
                  tone={recommendation.data_coverage === "COMPLETE" ? "success" : "neutral"}
                />
              ) : null}
            </div>
          </div>
          <p className="text-[#263B53]">{recommendation.reason}</p>
          {recommendation.selection_reasons && recommendation.selection_reasons.length > 0 ? (
            <ul className="list-disc pl-4 space-y-0.5 text-[#263B53]">
              {recommendation.selection_reasons.map((sr) => (
                <li key={sr}>{sr}</li>
              ))}
            </ul>
          ) : null}
          {recommendation.unknown_info && recommendation.unknown_info.length > 0 ? (
            <div className="rounded-lg border border-[#F2A93B]/40 bg-[#F2A93B]/10 p-2 text-[#78350F]">
              {recommendation.unknown_info.map((info) => (
                <p key={info}>{info}</p>
              ))}
            </div>
          ) : null}
        </div>
      )}

      {recommendation.rejected_routes && recommendation.rejected_routes.length > 0 ? (
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs space-y-1.5">
          <p className="font-semibold text-[#101B2D]">Why Other Routes Were Not Selected</p>
          <ul className="space-y-1 text-[#475569]">
            {recommendation.rejected_routes.map((rej) => (
              <li key={rej.route_id}>
                <strong className="text-[#101B2D]">{rej.route_name}</strong> ({rej.eligibility}):{" "}
                {rej.reasons.join(" ")}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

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
                  {route.restrictions ? (
                    <StatusBadge
                      label={
                        route.restrictions.status === "VIOLATION"
                          ? `Truck Violation (${route.restrictions.violation_count})`
                          : route.restrictions.status === "UNKNOWN"
                          ? "Restrictions: UNKNOWN"
                          : route.restrictions.status === "WARNING"
                          ? `Road Warning (${route.restrictions.warning_count})`
                          : "Truck Compatible"
                      }
                      tone={RESTRICTION_TONE[route.restrictions.status]}
                    />
                  ) : null}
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
