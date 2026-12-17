import type {
  AdvisoryRiskLevel,
  AnalyzedRoute,
  RestrictionStatus,
  RouteSafetyRecommendation,
} from "../../types/weather";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge, type BadgeTone } from "../common/StatusBadge";

export interface RouteDetailPanelProps {
  route: AnalyzedRoute;
  recommendation: RouteSafetyRecommendation;
}

const ADVISORY_TONE: Record<AdvisoryRiskLevel, BadgeTone> = {
  LOW: "success",
  MEDIUM: "warning",
  HIGH: "danger",
  CRITICAL: "danger",
  UNKNOWN: "neutral",
};

const RESTRICTION_TONE: Record<RestrictionStatus, BadgeTone> = {
  COMPATIBLE: "success",
  WARNING: "warning",
  VIOLATION: "danger",
  UNKNOWN: "neutral",
};

export function RouteDetailPanel({ route, recommendation }: RouteDetailPanelProps) {
  const ra = route.risk_assessment;
  const isRec = route.route_id === recommendation.recommended_route_id;

  return (
    <Card padding="lg" className="space-y-4">
      <SectionHeader
        title={`Selected Route Details — ${route.route_name}`}
        subtitle="Not truck-certified; evaluated against available Open-Meteo and OpenStreetMap tags."
        badge={
          <StatusBadge
            label={
              isRec
                ? recommendation.recommendation_status || "RECOMMENDED"
                : ra?.eligibility ?? (route.risk_summary.eligible ? "ELIGIBLE" : "INELIGIBLE")
            }
            tone={
              ra?.eligibility === "INELIGIBLE" || !route.risk_summary.eligible
                ? "danger"
                : isRec
                ? "success"
                : "neutral"
            }
          />
        }
      />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Distance</p>
          <p className="font-bold text-[#101B2D]">{route.distance_km} km</p>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Estimated Duration</p>
          <p className="font-bold text-[#101B2D]">{route.duration_formatted}</p>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Overall Risk</p>
          <div className="mt-0.5">
            <StatusBadge
              label={ra?.overall_risk_level ?? route.risk_summary.overall_risk_level}
              tone={ra ? ADVISORY_TONE[ra.overall_risk_level] : "neutral"}
            />
          </div>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Eligibility</p>
          <div className="mt-0.5">
            <StatusBadge
              label={ra?.eligibility ?? (route.risk_summary.eligible ? "ELIGIBLE" : "INELIGIBLE")}
              tone={
                ra?.eligibility === "INELIGIBLE" || !route.risk_summary.eligible
                  ? "danger"
                  : "success"
              }
            />
          </div>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Weather Risk</p>
          <div className="mt-0.5">
            <StatusBadge
              label={ra?.weather_risk.level ?? route.risk_summary.overall_risk_level}
              tone={ra ? ADVISORY_TONE[ra.weather_risk.level] : "neutral"}
            />
          </div>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Truck Compatibility</p>
          <div className="mt-0.5">
            <StatusBadge
              label={
                ra?.truck_compatibility.verification_status ??
                ra?.truck_compatibility.status ??
                route.restrictions?.status ??
                "UNKNOWN"
              }
              tone={
                ra
                  ? RESTRICTION_TONE[ra.truck_compatibility.status]
                  : route.restrictions
                  ? RESTRICTION_TONE[route.restrictions.status]
                  : "neutral"
              }
            />
          </div>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Road Hazard Risk</p>
          <div className="mt-0.5">
            <StatusBadge
              label={
                ra?.road_hazard_risk.status
                  ? `${ra.road_hazard_risk.status} (${ra.road_hazard_risk.unique_hazard_count ?? ra.road_hazard_risk.hazard_count})`
                  : ra?.road_hazard_risk.level ?? "UNKNOWN"
              }
              tone={ra ? ADVISORY_TONE[ra.road_hazard_risk.level] : "neutral"}
            />
          </div>
        </div>
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5">
          <p className="text-[#64748B]">Data Coverage</p>
          <p className="font-bold text-[#101B2D]">
            {ra?.data_coverage.status ?? route.restrictions?.data_coverage ?? "UNKNOWN"}
          </p>
        </div>
      </div>

      {ra && (ra.warnings.length > 0 || ra.data_coverage.notice) ? (
        <div className="rounded-xl border border-[#F2A93B]/40 bg-[#F2A93B]/10 p-3 text-xs text-[#78350F] space-y-1">
          <p className="font-semibold">Warnings &amp; Unknown Data Notices</p>
          {ra.data_coverage.notice ? <p>{ra.data_coverage.notice}</p> : null}
          {Array.from(new Set(ra.warnings))
            .filter((w) => w !== ra.data_coverage.notice)
            .map((w) => (
              <p key={w}>{w}</p>
            ))}
        </div>
      ) : null}
    </Card>
  );
}
