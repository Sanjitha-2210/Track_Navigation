import { useEffect } from "react";
import { CloudSun, ShieldAlert } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { useActiveJourney } from "../context/ActiveJourneyContext";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  StatusBadge,
} from "../components/common";
import { RouteSummary } from "../components/routes";
import {
  CheckpointTimeline,
  ForecastHeatmapSlider,
  RouteDetailPanel,
  RouteRestrictionsCard,
  RouteSafetyComparison,
  WeatherRiskMap,
} from "../components/weather";
import { useWeatherAnalysis } from "../hooks/useWeatherAnalysis";
import type { ValidatedJourney } from "../types/journey";
import type { RouteOption } from "../types/route";

import type { WeatherAnalyzeResponse } from "../types/weather";

export function WeatherIntelligencePage() {
  const location = useLocation();
  const navigate = useNavigate();
  const {
    activeJourney,
    activeRoutes,
    selectedRoute,
    weatherAnalysis,
    setActiveJourney,
    setWeatherAnalysis,
  } = useActiveJourney();
  const state = location.state as {
    validatedJourney?: ValidatedJourney;
    selectedRoute?: RouteOption;
    routes?: RouteOption[];
    weatherAnalysis?: WeatherAnalyzeResponse;
  } | null;

  const journey = state?.validatedJourney ?? activeJourney;
  const routes =
    state?.routes ??
    (state?.selectedRoute
      ? [state.selectedRoute]
      : activeRoutes.length > 0
      ? activeRoutes
      : selectedRoute
      ? [selectedRoute]
      : undefined);
  const precomputedAnalysis = state?.weatherAnalysis ?? weatherAnalysis;

  const {
    intervalMiles,
    setIntervalMiles,
    data,
    activeRouteId,
    setActiveRouteId,
    activeRoute,
    heatmapHourIndex,
    setHeatmapHourIndex,
    isLoading,
    error,
    retry,
  } = useWeatherAnalysis(journey, routes, precomputedAnalysis);

  useEffect(() => {
    if (journey && activeJourney?.journey_id !== journey.journey_id) {
      setActiveJourney(journey);
    }
  }, [journey, activeJourney?.journey_id, setActiveJourney]);

  useEffect(() => {
    if (data) {
      setWeatherAnalysis(data);
    }
  }, [data, setWeatherAnalysis]);

  if (!journey) {
    return (
      <div className="space-y-6">
        <header className="space-y-1">
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#101B2D] sm:text-3xl">
            Weather Intelligence &amp; Risk Analysis
          </h1>
          <p className="text-sm text-[#475569]">
            Checkpoint-based Open-Meteo forecasts and load-aware truck safety scoring.
          </p>
        </header>

        <Card padding="lg">
          <EmptyState
            icon={<CloudSun className="h-6 w-6 text-[#0E6E91]" />}
            title="No Confirmed Route Selected"
            description="Plan your journey and generate routes first so RouteWise AI can sample weather checkpoints along each corridor."
            action={
              <Button
                variant="secondary"
                size="md"
                onClick={() => navigate("/plan-journey")}
              >
                Start at Plan a Journey
              </Button>
            }
          />
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <header className="space-y-1">
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#101B2D] sm:text-3xl">
            Weather Intelligence &amp; Risk Analysis
          </h1>
          <p className="text-sm text-[#475569]">
            Forecasts evaluated against your{" "}
            <strong>{journey.load_weight_lb.toLocaleString("en-US")} lb</strong>{" "}
            truck load.
          </p>
          {data ? (
            <div className="pt-1">
              <StatusBadge
                label={
                  data.provider_status === "UNAVAILABLE" ||
                  data.weather_provider === "none"
                    ? "Weather data unavailable — risk UNKNOWN"
                    : data.fallback_used || data.weather_provider === "weatherapi"
                    ? "Weather source: WeatherAPI (Fallback)"
                    : "Weather source: Open-Meteo"
                }
                tone={
                  data.provider_status === "UNAVAILABLE" ||
                  data.weather_provider === "none"
                    ? "neutral"
                    : data.fallback_used || data.weather_provider === "weatherapi"
                    ? "warning"
                    : "success"
                }
              />
            </div>
          ) : null}
        </header>

        {/* Configurable 10 / 25 / 50 mile checkpoint interval */}
        <div className="flex items-center gap-2 rounded-xl border border-[#E2E8F0] bg-white p-1.5 shadow-xs">
          <span className="px-2 text-xs font-semibold text-[#64748B]">
            Checkpoint Interval:
          </span>
          {([10, 25, 50] as const).map((interval) => (
            <button
              key={interval}
              type="button"
              onClick={() => setIntervalMiles(interval)}
              className={`min-h-[34px] rounded-lg px-3 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                intervalMiles === interval
                  ? "bg-[#101B2D] text-white"
                  : "text-[#263B53] hover:bg-[#F4F7FB]"
              }`}
            >
              {interval} mi
            </button>
          ))}
        </div>
      </div>

      <RouteSummary journey={journey} />

      {isLoading ? (
        <LoadingState label="Sampling route checkpoints & fetching Open-Meteo forecasts..." />
      ) : error ? (
        <ErrorState
          title="Weather Analysis Failed"
          message={error.message}
          onRetry={() => {
            void retry();
          }}
        />
      ) : data && activeRoute ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <div className="xl:col-span-2 space-y-6">
              <WeatherRiskMap
                origin={journey.origin}
                destination={journey.destination}
                route={activeRoute}
                routes={data.routes}
                recommendedRouteId={data.recommendation.recommended_route_id}
                onSelectRoute={setActiveRouteId}
              />
              <RouteDetailPanel
                route={activeRoute}
                recommendation={data.recommendation}
              />
            </div>

            <div className="space-y-4">
              <RouteSafetyComparison
                routes={data.routes}
                recommendation={data.recommendation}
                activeRouteId={activeRouteId}
                onSelectRoute={setActiveRouteId}
              />

              <Button
                variant="outline"
                size="md"
                className="w-full"
                onClick={() =>
                  navigate("/risk-analytics", {
                    state: { validatedJourney: journey, analysis: data },
                  })
                }
                leftIcon={<ShieldAlert className="h-4 w-4" />}
              >
                Open Detailed Risk Analytics
              </Button>
            </div>
          </div>

          {activeRoute.restrictions ? (
            <RouteRestrictionsCard restrictions={activeRoute.restrictions} />
          ) : null}

          <ForecastHeatmapSlider
            hours={data.heatmap_hours}
            selectedIndex={heatmapHourIndex}
            onChangeIndex={setHeatmapHourIndex}
          />

          <CheckpointTimeline
            routeName={activeRoute.route_name}
            checkpoints={activeRoute.checkpoints}
            intervalMiles={data.interval_miles}
          />
        </div>
      ) : null}
    </div>
  );
}
