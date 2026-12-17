import { useCallback, useEffect, useRef, useState } from "react";
import { analyzeWeatherAndRisk } from "../services/weatherService";
import type { ApiClientError } from "../types/api";
import type { ValidatedJourney } from "../types/journey";
import type { RouteOption } from "../types/route";
import type { WeatherAnalyzeResponse } from "../types/weather";

export function useWeatherAnalysis(
  journey: ValidatedJourney | null,
  routes?: RouteOption[],
  initialData?: WeatherAnalyzeResponse | null
) {
  const [intervalMiles, setIntervalMiles] = useState<10 | 25 | 50>(25);
  const matchingInitial =
    initialData &&
    journey &&
    initialData.journey_id === journey.journey_id &&
    initialData.interval_miles === intervalMiles
      ? initialData
      : null;
  const [data, setData] = useState<WeatherAnalyzeResponse | null>(matchingInitial);
  const [activeRouteId, setActiveRouteId] = useState<string | null>(
    matchingInitial?.recommendation.recommended_route_id ??
      matchingInitial?.routes[0]?.route_id ??
      null
  );
  const [heatmapHourIndex, setHeatmapHourIndex] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<ApiClientError | null>(null);
  const lastRequestKeyRef = useRef<string | null>(
    matchingInitial ? `${journey!.journey_id}:${intervalMiles}` : null
  );
  const inFlightKeyRef = useRef<string | null>(null);

  const runAnalysis = useCallback(
    async (force = false) => {
      if (!journey) return;
      const reqKey = `${journey.journey_id}:${intervalMiles}`;
      if (inFlightKeyRef.current === reqKey) {
        return;
      }
      if (!force && lastRequestKeyRef.current === reqKey) {
        return;
      }
      inFlightKeyRef.current = reqKey;
      lastRequestKeyRef.current = reqKey;

      setIsLoading(true);
      setError(null);

      try {
        const response = await analyzeWeatherAndRisk({
          journey,
          routes,
          intervalMiles,
        });
        setData(response);
        setActiveRouteId(
          response.recommendation.recommended_route_id ??
            response.routes[0]?.route_id ??
            null
        );
        setHeatmapHourIndex(0);
      } catch (err) {
        lastRequestKeyRef.current = null;
        setError(err as ApiClientError);
      } finally {
        if (inFlightKeyRef.current === reqKey) {
          inFlightKeyRef.current = null;
        }
        setIsLoading(false);
      }
    },
    [journey, routes, intervalMiles]
  );

  useEffect(() => {
    void runAnalysis(false);
  }, [runAnalysis]);

  const retry = useCallback(() => runAnalysis(true), [runAnalysis]);

  const activeRoute =
    data?.routes.find((r) => r.route_id === activeRouteId) ??
    data?.routes[0] ??
    null;

  return {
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
  };
}
