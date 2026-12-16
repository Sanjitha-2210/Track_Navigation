import { apiClient, normalizeApiError } from "./apiClient";
import type { ValidatedJourney } from "../types/journey";
import type { RouteGenerateResponse, RouteSelectResponse } from "../types/route";

export async function generateRoutes(
  journey: ValidatedJourney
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
      },
      {
        timeout: 15000,
      }
    );
    return response.data;
  } catch (error) {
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
