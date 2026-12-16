import { apiClient, normalizeApiError } from "./apiClient";
import type { HealthResponse } from "../types/api";

export async function fetchBackendHealth(): Promise<HealthResponse> {
  try {
    const response = await apiClient.get<HealthResponse>("/health/");
    return response.data;
  } catch (error) {
    throw normalizeApiError(error);
  }
}
