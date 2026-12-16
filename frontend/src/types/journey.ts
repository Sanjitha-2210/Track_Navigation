import type { SelectedLocation } from "./location";

export interface JourneyValidatePayload {
  origin: SelectedLocation;
  destination: SelectedLocation;
  departure_datetime: string;
  departure_timezone: string;
  load_weight_lb: number;
}

export interface ValidatedJourney {
  journey_id: string;
  origin: SelectedLocation;
  destination: SelectedLocation;
  departure_datetime: string;
  departure_timezone: string;
  load_weight_lb: number;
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
