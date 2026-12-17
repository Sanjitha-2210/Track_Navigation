import type { SelectedLocation } from "./location";

export type TruckType =
  | "rigid_2_axle"
  | "rigid_3_axle"
  | "semi_trailer"
  | "multi_axle_heavy"
  | "tanker"
  | "container"
  | "custom";

export interface TruckProfileInput {
  truck_type: TruckType;
  height_m: number;
  width_m: number;
  length_m: number;
  tare_weight_kg: number;
  payload_capacity_kg: number;
  actual_payload_kg: number;
  gross_weight_kg?: number | null;
  axle_count: number;
  max_axle_load_kg?: number | null;
  is_loaded: boolean;
}

export interface NormalizedTruckProfile {
  truck_type: TruckType;
  height_m: number | null;
  width_m: number | null;
  length_m: number | null;
  tare_weight_kg: number | null;
  payload_capacity_kg: number | null;
  actual_payload_kg: number | null;
  gross_weight_kg: number | null;
  effective_gvw_kg: number;
  effective_gvw_lb: number;
  axle_count: number | null;
  max_axle_load_kg: number | null;
  is_loaded: boolean;
  dimensions_specified: boolean;
}

export interface SavedTruckProfile extends NormalizedTruckProfile {
  id: string;
  name: string;
  created_at?: string;
}

export interface SavedTruckProfilePayload extends TruckProfileInput {
  name: string;
}

export interface JourneyValidatePayload {
  origin: SelectedLocation;
  destination: SelectedLocation;
  departure_datetime: string;
  departure_timezone: string;
  load_weight_lb: number;
  truck_profile?: TruckProfileInput;
}

export interface ValidatedJourney {
  journey_id: string;
  origin: SelectedLocation;
  destination: SelectedLocation;
  departure_datetime: string;
  departure_timezone: string;
  load_weight_lb: number;
  truck_profile?: NormalizedTruckProfile;
  validation_status: "valid";
}

export interface JourneyValidateResponse {
  success: boolean;
  message: string;
  journey: ValidatedJourney;
  next_step: string;
}

export interface JourneyFormErrors {
  origin?: string;
  destination?: string;
  departureDate?: string;
  departureTime?: string;
  loadWeight?: string;
  general?: string;
}

export type JourneyWorkflowStage = "editing" | "review" | "confirmed";
