import { apiClient, normalizeApiError } from "./apiClient";
import type { ValidatedJourney } from "../types/journey";
import type { RouteOption } from "../types/route";
import type { WeatherAnalyzeResponse } from "../types/weather";

const WEATHER_ANALYZE_TIMEOUT_MS = 60000;
const inFlightWeatherRequests = new Map<string, Promise<WeatherAnalyzeResponse>>();

export async function analyzeWeatherAndRisk(params: {
  journey: ValidatedJourney;
  routes?: RouteOption[];
  intervalMiles: 10 | 25 | 50;
}): Promise<WeatherAnalyzeResponse> {
  const dedupeKey = `${params.journey.journey_id}:${params.intervalMiles}:${params.journey.load_weight_lb}`;
  const existing = inFlightWeatherRequests.get(dedupeKey);
  if (existing) {
    return existing;
  }

  const requestPromise = (async () => {
    try {
      const response = await apiClient.post<WeatherAnalyzeResponse>(
        "/weather/analyze/",
        {
          journey_id: params.journey.journey_id,
          interval_miles: params.intervalMiles,
          journey: params.journey,
          routes: params.routes,
          truck_profile: params.journey.truck_profile,
          include_restrictions: true,
        },
        {
          timeout: WEATHER_ANALYZE_TIMEOUT_MS,
        }
      );
      return response.data;
    } catch (error) {
      throw normalizeApiError(error);
    } finally {
      inFlightWeatherRequests.delete(dedupeKey);
    }
  })();

  inFlightWeatherRequests.set(dedupeKey, requestPromise);
  return requestPromise;
}
