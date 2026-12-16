import {
  AlertTriangle,
  CloudSun,
  Compass,
  Route,
  ShieldCheck,
} from "lucide-react";
import { ErrorState, SectionHeader, StatusBadge } from "../components/common";
import {
  JourneyPlannerCard,
  RecentActivityCard,
  RouteOverviewCard,
  StatCard,
  WeatherCard,
} from "../components/dashboard";
import type { ApiClientError, BackendConnectionState } from "../types/api";
import {
  SAMPLE_RECENT_ACTIVITIES,
  SAMPLE_STATS,
  SAMPLE_WEATHER_METRICS,
} from "../utils/sampleData";

export interface OverviewPageProps {
  connectionState: BackendConnectionState;
  error: ApiClientError | null;
  onRecheckHealth: () => void;
}

const STAT_ICONS = {
  "routes-analyzed": <Route className="h-5 w-5" />,
  "weather-checkpoints": <Compass className="h-5 w-5" />,
  "high-risk-alerts": <AlertTriangle className="h-5 w-5" />,
  "safe-journeys": <ShieldCheck className="h-5 w-5" />,
} as const;

export function OverviewPage({
  connectionState,
  error,
  onRecheckHealth,
}: OverviewPageProps) {
  return (
    <div className="space-y-6">
      {/* Live backend connection alert when unavailable */}
      {connectionState === "unavailable" && error ? (
        <ErrorState
          title="Backend API Connection Unavailable"
          message={`${error.message} Ensure the Django server is running on the configured API URL.`}
          onRetry={onRecheckHealth}
        />
      ) : null}

      {/* Welcome hero section */}
      <section
        aria-labelledby="welcome-heading"
        className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-[#101B2D] via-[#182740] to-[#263B53] p-6 text-white shadow-sm sm:p-8"
      >
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-[#36C5F0]/15 blur-3xl"
        />
        <div className="relative z-10 flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div className="max-w-2xl space-y-2">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#36C5F0]/35 bg-[#36C5F0]/10 px-3 py-1 text-xs font-semibold text-[#36C5F0]">
              <span>Safety-First Freight Intelligence</span>
            </div>
            <h1
              id="welcome-heading"
              className="font-display text-2xl font-extrabold tracking-tight text-white sm:text-3xl"
            >
              Drive Smarter. Travel Safer.
            </h1>
            <p className="text-sm leading-relaxed text-[#CBD5E1]">
              RouteWise AI evaluates truck routes against forecasted wind,
              rainfall, snowfall, and load-dependent safety thresholds—helping
              dispatchers and drivers choose the safest eligible corridor.
            </p>
          </div>

          <div className="flex shrink-0 flex-col items-start gap-2 rounded-xl border border-white/10 bg-white/5 px-4 py-3 text-xs md:items-end">
            <span className="font-semibold text-[#36C5F0]">
              Module 01 Foundation
            </span>
            <span className="text-[#CBD5E1]">
              3-Route &amp; Weather Engines: Planned
            </span>
          </div>
        </div>
      </section>

      {/* Journey planning preview card */}
      <JourneyPlannerCard />

      {/* Sample statistics cards */}
      <section aria-labelledby="stats-heading" className="space-y-3">
        <SectionHeader
          title="Fleet Safety Snapshot"
          subtitle="Illustrative demo statistics showing how analyzed corridors will be summarized."
          badge={<StatusBadge label="Sample Demo Stats" tone="neutral" />}
        />
        <div
          id="stats-heading"
          className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4"
        >
          {SAMPLE_STATS.map((stat) => (
            <StatCard
              key={stat.id}
              stat={stat}
              icon={
                STAT_ICONS[stat.id as keyof typeof STAT_ICONS] ?? (
                  <Route className="h-5 w-5" />
                )
              }
            />
          ))}
        </div>
      </section>

      {/* Route overview + Weather intelligence */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <RouteOverviewCard />
        </div>

        <section
          aria-labelledby="weather-heading"
          className="flex flex-col gap-4 rounded-xl border border-[#E2E8F0] bg-white p-6 shadow-[0_1px_2px_rgba(16,27,45,0.04)]"
        >
          <SectionHeader
            title="Weather Intelligence"
            subtitle="Sample checkpoint thresholds (not live weather data)."
            badge={
              <StatusBadge
                label="Sample Data"
                tone="info"
                icon={<CloudSun className="h-3 w-3" />}
              />
            }
          />
          <div id="weather-heading" className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-1">
            {SAMPLE_WEATHER_METRICS.map((metric) => (
              <WeatherCard key={metric.id} metric={metric} />
            ))}
          </div>
          <p className="text-[11px] text-[#64748B]">
            Live route forecasts powered by{" "}
            <a
              href="https://open-meteo.com/"
              target="_blank"
              rel="noopener noreferrer"
              className="underline hover:text-[#101B2D]"
            >
              Open-Meteo.com (CC BY 4.0)
            </a>
            .
          </p>
        </section>
      </div>

      {/* Recent activity */}
      <RecentActivityCard activities={SAMPLE_RECENT_ACTIVITIES} />
    </div>
  );
}
