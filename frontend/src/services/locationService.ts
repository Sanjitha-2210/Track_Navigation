import axios from "axios";
import { apiClient, normalizeApiError } from "./apiClient";
import type { LocationSearchResponse, LocationSuggestion } from "../types/location";

export async function searchLocations(
  query: string,
  signal?: AbortSignal
): Promise<LocationSuggestion[]> {
  try {
    const response = await apiClient.get<LocationSearchResponse>(
      "/locations/search/",
      {
        params: { q: query.trim() },
        signal,
      }
    );
    return response.data.results ?? [];
  } catch (error) {
    if (axios.isCancel(error)) {
      throw error;
    }
    throw normalizeApiError(error);
  }
}
