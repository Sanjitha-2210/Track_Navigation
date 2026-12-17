import type {
  AdvisoryRiskLevel,
  AnalyzedRoute,
} from "../../types/weather";
import { Card } from "../common/Card";
import { StatusBadge, type BadgeTone } from "../common/StatusBadge";

export interface RiskAssessmentBreakdownProps {
  route: AnalyzedRoute;
}

const ADVISORY_TONE: Record<AdvisoryRiskLevel, BadgeTone> = {
  LOW: "success",
  MEDIUM: "warning",
  HIGH: "danger",
  CRITICAL: "danger",
  UNKNOWN: "neutral",
};

const RESTRICTION_TONE: Record<string, BadgeTone> = {
  COMPATIBLE: "success",
  VERIFIED_COMPATIBLE: "success",
  WARNING: "warning",
  VIOLATION: "danger",
  CONFIRMED_INCOMPATIBLE: "danger",
  UNKNOWN: "neutral",
  DATA_UNAVAILABLE: "warning",
};

const HAZARD_STATUS_TONE: Record<string, BadgeTone> = {
  VERIFIED: "success",
  PARTIALLY_VERIFIED: "warning",
  UNKNOWN: "neutral",
  DATA_UNAVAILABLE: "warning",
};

export function RiskAssessmentBreakdown({ route }: RiskAssessmentBreakdownProps) {
  const ra = route.risk_assessment;
  if (!ra) {
    return null;
  }

  const truckVerif =
    ra.truck_compatibility.verification_status ?? ra.truck_compatibility.status;
  const hazardStatus =
    ra.road_hazard_risk.status ?? ra.road_hazard_risk.level;
  const hazardCount =
    ra.road_hazard_risk.unique_hazard_count ?? ra.road_hazard_risk.hazard_count;
  const verifiedSegs =
    ra.truck_compatibility.verified_segments ?? ra.truck_compatibility.compatible_count;
  const incompatibleSegs =
    ra.truck_compatibility.incompatible_segments ?? ra.truck_compatibility.violation_count;
  const unknownSegs =
    ra.truck_compatibility.unknown_segments ?? ra.truck_compatibility.unknown_count;

  return (
    <Card padding="lg" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-base font-bold text-[#101B2D]">
          {route.route_name}
        </h2>
        <div className="flex flex-wrap gap-1.5">
          <StatusBadge
            label={ra.eligibility}
            tone={ra.eligibility === "ELIGIBLE" ? "success" : "danger"}
          />
          <StatusBadge
            label={`Overall: ${ra.overall_risk_level}`}
            tone={ADVISORY_TONE[ra.overall_risk_level]}
          />
        </div>
      </div>

      <dl className="space-y-1.5 text-xs">
        <div className="flex justify-between">
          <dt className="text-[#64748B]">Weather Risk</dt>
          <dd className="font-bold text-[#101B2D]">
            <StatusBadge
              label={
                ra.weather_risk.score !== null
                  ? `${ra.weather_risk.level} (${ra.weather_risk.score}/100)`
                  : ra.weather_risk.level
              }
              tone={ADVISORY_TONE[ra.weather_risk.level]}
            />
          </dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-[#64748B]">Truck Compatibility</dt>
          <dd className="font-bold text-[#101B2D]">
            <StatusBadge
              label={truckVerif}
              tone={RESTRICTION_TONE[truckVerif] ?? "neutral"}
            />
          </dd>
        </div>
        <div className="flex justify-between text-[11px] text-[#64748B]">
          <dt>Segment Breakdown</dt>
          <dd className="font-medium text-[#334155]">
            {verifiedSegs} verified · {incompatibleSegs} incompatible · {unknownSegs} unknown
          </dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-[#64748B]">Road Hazards</dt>
          <dd className="font-bold text-[#101B2D]">
            <StatusBadge
              label={
                hazardStatus === "UNKNOWN" || hazardStatus === "DATA_UNAVAILABLE"
                  ? hazardStatus
                  : `${hazardStatus} (${hazardCount})`
              }
              tone={
                hazardCount > 0 && ra.road_hazard_risk.level !== "LOW"
                  ? ADVISORY_TONE[ra.road_hazard_risk.level]
                  : (HAZARD_STATUS_TONE[hazardStatus] ?? ADVISORY_TONE[ra.road_hazard_risk.level])
              }
            />
          </dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-[#64748B]">Combined Score</dt>
          <dd className="font-bold text-[#101B2D]">
            {ra.risk_score !== null ? `${ra.risk_score} / 100` : "UNKNOWN"}
          </dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-[#64748B]">Data Coverage</dt>
          <dd className="font-bold text-[#101B2D]">
            {ra.data_coverage.status} ({ra.data_coverage.restrictions_coverage})
          </dd>
        </div>
      </dl>

      {ra.reasons.length > 0 ? (
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5 text-xs">
          <p className="font-semibold text-[#101B2D]">Assessment Reasons</p>
          <ul className="mt-1 list-disc pl-4 space-y-0.5 text-[#334155]">
            {ra.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {ra.warnings.length > 0 ? (
        <div className="rounded-lg border border-[#F2A93B]/40 bg-[#F2A93B]/10 p-2.5 text-xs text-[#78350F]">
          <p className="font-semibold">Warnings &amp; Coverage Notices</p>
          <ul className="mt-1 list-disc pl-4 space-y-0.5">
            {ra.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {ra.road_hazard_risk.hazards.length > 0 ? (
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5 text-xs space-y-1">
          <p className="font-semibold text-[#101B2D]">Detected Road Hazards</p>
          <ul className="space-y-1 text-[#334155]">
            {ra.road_hazard_risk.hazards.slice(0, 5).map((h, i) => (
              <li key={i} className="flex flex-col">
                <span className="font-medium">
                  [{h.severity}] {h.road_name || "Road segment"} — {h.message}
                </span>
                <span className="text-[10px] text-[#64748B]">
                  Source: {h.source}
                  {h.distance_from_route_m !== null ? ` · ${h.distance_from_route_m} m from route` : ""}
                  {"last_updated" in h && h.last_updated ? ` · Updated: ${h.last_updated}` : ""}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <p className="text-[11px] text-[#64748B]">
        {ra.attribution.join(" · ")}
        {ra.road_hazard_risk.last_updated ? ` · Hazards checked: ${ra.road_hazard_risk.last_updated}` : ""}
      </p>
    </Card>
  );
}
