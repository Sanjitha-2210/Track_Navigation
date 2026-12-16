import { ArrowLeft, ShieldCheck } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { Button, Card, EmptyState, SectionHeader, StatusBadge } from "../components/common";
import type { ValidatedJourney } from "../types/journey";
import type { WeatherAnalyzeResponse } from "../types/weather";

export function RiskAnalyticsPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const state = location.state as {
    validatedJourney?: ValidatedJourney;
    analysis?: WeatherAnalyzeResponse;
  } | null;

  const journey = state?.validatedJourney ?? null;
  const analysis = state?.analysis ?? null;

  if (!journey || !analysis) {
    return (
      <div className="space-y-6">
        <header className="space-y-1">
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#101B2D] sm:text-3xl">
            Risk Analytics
          </h1>
          <p className="text-sm text-[#475569]">
            Priority-based route safety breakdown and load-dependent thresholds.
          </p>
        </header>

        <Card padding="lg">
          <EmptyState
            icon={<ShieldCheck className="h-6 w-6 text-[#0E6E91]" />}
            title="No Risk Analysis Active"
            description="Run a journey through Route Analysis and Weather Intelligence to view the detailed safety ranking breakdown."
            action={
              <Button
                variant="secondary"
                size="md"
                onClick={() => navigate("/plan-journey")}
              >
                Go to Plan a Journey
              </Button>
            }
          />
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <header className="space-y-1">
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#101B2D] sm:text-3xl">
            Risk Analytics Breakdown
          </h1>
          <p className="text-sm text-[#475569]">
            {journey.origin.name} → {journey.destination.name} ·{" "}
            {journey.load_weight_lb.toLocaleString("en-US")} lb
          </p>
        </header>

        <Button
          variant="outline"
          size="md"
          onClick={() =>
            navigate("/weather-intelligence", {
              state: { validatedJourney: journey },
            })
          }
          leftIcon={<ArrowLeft className="h-4 w-4" />}
        >
          Back to Weather Intelligence
        </Button>
      </div>

      <Card padding="lg" className="space-y-4">
        <SectionHeader
          title="Priority Recommendation Criteria"
          subtitle={analysis.recommendation.reason}
          badge={
            <StatusBadge
              label={`Winner: ${analysis.recommendation.route_name ?? "—"}`}
              tone="success"
            />
          }
        />

        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5">
          {analysis.recommendation.ranking_criteria.map((criterion) => (
            <li
              key={criterion}
              className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs font-medium text-[#263B53]"
            >
              {criterion}
            </li>
          ))}
        </ul>
      </Card>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {analysis.routes.map((route) => (
          <Card key={route.route_id} padding="lg" className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-base font-bold text-[#101B2D]">
                {route.route_name}
              </h2>
              {route.is_recommended_safe_route ? (
                <StatusBadge label="Recommended" tone="success" />
              ) : null}
            </div>
            <dl className="space-y-1.5 text-xs">
              <div className="flex justify-between">
                <dt className="text-[#64748B]">Peak Risk Level</dt>
                <dd className="font-bold text-[#101B2D]">
                  {route.risk_summary.overall_risk_level}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#64748B]">Average Risk Score</dt>
                <dd className="font-bold text-[#101B2D]">
                  {route.risk_summary.average_risk_score} / 100
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#64748B]">Severe-Risk Miles</dt>
                <dd className="font-bold text-[#101B2D]">
                  {route.risk_summary.severe_risk_miles} mi
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#64748B]">High-Risk Miles</dt>
                <dd className="font-bold text-[#101B2D]">
                  {route.risk_summary.high_risk_miles} mi
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#64748B]">No-Travel Miles</dt>
                <dd className="font-bold text-[#101B2D]">
                  {route.risk_summary.no_travel_miles} mi
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#64748B]">Travel Duration</dt>
                <dd className="font-bold text-[#101B2D]">
                  {route.duration_formatted}
                </dd>
              </div>
            </dl>
          </Card>
        ))}
      </div>
    </div>
  );
}
