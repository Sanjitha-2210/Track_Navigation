import type { ValidatedJourney } from "./journey";
import type { RouteRestrictionEvaluation } from "./weather";

export interface RouteStep {
  road_name: string;
  maneuver_type: string;
  maneuver_modifier: string;
  distance_meters: number;
  duration_seconds: number;
}

export interface GeoJsonLineString {
  type: "LineString";
  coordinates: [number, number][];
}

export interface RouteOption {
  route_id: string;
  route_name: string;
  provider: string;
  routing_mode?: string;
  restriction_verification_status?: string;
  distance_meters: number;
  distance_km: number;
  duration_seconds: number;
  duration_minutes: number;
  duration_formatted: string;
  estimated_arrival_datetime: string;
  summary: string;
  geometry: GeoJsonLineString;
  steps: RouteStep[];
  delta_distance_km: number;
  delta_duration_minutes: number;
  preliminary_score: number;
  badges: string[];
  restrictions?: RouteRestrictionEvaluation;
  truck_compatibility?: {
    status: string;
    verification_status: string;
    eligible_for_truck: boolean;
    violation_count: number;
    warning_count: number;
  };
  warnings?: string[];
  recommendation_reasons?: string[];
}

export interface RouteComparisonSummary {
  shortest_route_id: string | null;
  fastest_route_id: string | null;
  preliminary_recommended_route_id: string | null;
  scoring_method: string;
}

export interface RouteGenerateResponse {
  success: boolean;
  request_id?: string;
  status?: string;
  journey_id: string;
  routing_provider?: string;
  routing_mode?: string;
  recommended_route_id?: string | null;
  restriction_verification_status?: string;
  warnings?: string[];
  processing_metadata?: {
    total_duration_ms: number;
    stages_ms: Record<string, number>;
  };
  routes: RouteOption[];
  comparison: RouteComparisonSummary;
  alternatives_count: number;
  alternatives_notice: string | null;
  truck_notice: string;
}

export interface RouteSelectResponse {
  success: boolean;
  message: string;
  journey_id: string;
  journey: ValidatedJourney;
  selected_route: RouteOption;
  next_step: string;
}
