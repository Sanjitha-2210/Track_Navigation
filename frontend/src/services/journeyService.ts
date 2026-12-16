import { apiClient, normalizeApiError } from "./apiClient";
import type {
  JourneyValidatePayload,
  JourneyValidateResponse,
} from "../types/journey";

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
