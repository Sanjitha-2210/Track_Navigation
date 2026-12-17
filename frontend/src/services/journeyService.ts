import { apiClient, normalizeApiError } from "./apiClient";
import type {
  JourneyValidatePayload,
  JourneyValidateResponse,
  ValidatedJourney,
} from "../types/journey";
import type { RouteOption } from "../types/route";

export async function validateJourney(
  payload: JourneyValidatePayload
): Promise<JourneyValidateResponse> {
  try {
    const response = await apiClient.post<JourneyValidateResponse>(
      "/journeys/validate/",
      payload
    );
    return response.data;
  } catch (error) {
    throw normalizeApiError(error);
  }
}

export interface SavedJourneyResponse {
  success: boolean;
  journey: ValidatedJourney & { selected_route_id?: string | null };
  routes: RouteOption[];
}

export async function fetchSavedJourney(
  journeyId: string
): Promise<SavedJourneyResponse> {
  try {
    const response = await apiClient.get<SavedJourneyResponse>(
      `/journeys/${encodeURIComponent(journeyId)}/`
    );
    return response.data;
  } catch (error) {
    throw normalizeApiError(error);
  }
}
