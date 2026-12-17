import { apiClient, normalizeApiError } from "./apiClient";
import type { ValidatedJourney } from "../types/journey";
import type { RouteGenerateResponse, RouteSelectResponse } from "../types/route";

export async function generateRoutes(
  journey: ValidatedJourney,
  options?: { signal?: AbortSignal }
): Promise<RouteGenerateResponse> {
  try {
    const response = await apiClient.post<RouteGenerateResponse>(
      "/routes/generate/",
      {
        journey_id: journey.journey_id,
        origin: journey.origin,
        destination: journey.destination,
        departure_datetime: journey.departure_datetime,
        departure_timezone: journey.departure_timezone,
        load_weight_lb: journey.load_weight_lb,
        truck_profile: journey.truck_profile,
      },
      {
        timeout: 45000,
        signal: options?.signal,
      }
    );
    const data = response.data;
    if (!data || data.success !== true || !Array.isArray(data.routes)) {
      throw {
        kind: "server",
        message: "Backend returned an incomplete or invalid route response.",
      };
    }
    return data;
  } catch (error) {
    if (
      typeof error === "object" &&
      error !== null &&
      "kind" in error &&
      "message" in error
    ) {
      throw error;
    }
    throw normalizeApiError(error);
  }
}

export async function selectRoute(
  journeyId: string,
  routeId: string
): Promise<RouteSelectResponse> {
  try {
    const response = await apiClient.post<RouteSelectResponse>(
      "/routes/select/",
      {
        journey_id: journeyId,
        route_id: routeId,
      }
    );
    return response.data;
  } catch (error) {
    throw normalizeApiError(error);
  }
}
