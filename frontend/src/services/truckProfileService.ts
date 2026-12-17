import type {
  SavedTruckProfile,
  SavedTruckProfilePayload,
} from "../types/journey";
import { apiClient, normalizeApiError } from "./apiClient";

interface TruckProfileListResponse {
  success: boolean;
  count: number;
  truck_profiles: SavedTruckProfile[];
}

interface TruckProfileMutationResponse {
  success: boolean;
  truck_profile: SavedTruckProfile;
}

interface TruckProfileDeleteResponse {
  success: boolean;
  deleted_id: string;
}

export async function listSavedTruckProfiles(): Promise<SavedTruckProfile[]> {
  try {
    const response = await apiClient.get<TruckProfileListResponse>(
      "/truck-profiles/",
      { params: { named_only: "true" } }
    );
    return response.data.truck_profiles ?? [];
  } catch (err) {
    throw normalizeApiError(err);
  }
}

export async function createSavedTruckProfile(
  payload: SavedTruckProfilePayload
): Promise<SavedTruckProfile> {
  try {
    const response = await apiClient.post<TruckProfileMutationResponse>(
      "/truck-profiles/",
      payload
    );
    return response.data.truck_profile;
  } catch (err) {
    throw normalizeApiError(err);
  }
}

export async function updateSavedTruckProfile(
  profileId: string,
  payload: SavedTruckProfilePayload
): Promise<SavedTruckProfile> {
  try {
    const response = await apiClient.patch<TruckProfileMutationResponse>(
      `/truck-profiles/${profileId}/`,
      payload
    );
    return response.data.truck_profile;
  } catch (err) {
    throw normalizeApiError(err);
  }
}

export async function deleteSavedTruckProfile(profileId: string): Promise<void> {
  try {
    await apiClient.delete<TruckProfileDeleteResponse>(
      `/truck-profiles/${profileId}/`
    );
  } catch (err) {
    throw normalizeApiError(err);
  }
}
