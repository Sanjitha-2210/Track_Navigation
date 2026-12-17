import type { GeoJsonLineString } from "./route";

export type RiskLevel = "Low" | "Moderate" | "High" | "Severe" | "No Travel";
export type AdvisoryRiskLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL" | "UNKNOWN";
export type RestrictionStatus = "VIOLATION" | "WARNING" | "COMPATIBLE" | "UNKNOWN";

export type TruckVerificationStatus =
  | "VERIFIED_COMPATIBLE"
  | "CONFIRMED_INCOMPATIBLE"
  | "UNKNOWN"
  | "DATA_UNAVAILABLE";

export type HazardVerificationStatus =
  | "VERIFIED"
  | "PARTIALLY_VERIFIED"
  | "UNKNOWN"
  | "DATA_UNAVAILABLE";

export interface DetectedHazard {
  hazard_id?: string;
  type?: string;
  restriction_type: string;
  severity: string;
  source: string;
  verification_status?: string;
  last_updated?: string;
  distance_from_route_m: number | null;
  road_name: string;
  latitude: number | null;
  longitude: number | null;
  description?: string;
  message: string;
}

export interface RouteRiskAssessment {
  overall_risk_level: AdvisoryRiskLevel;
  eligibility: "ELIGIBLE" | "INELIGIBLE";
  risk_score: number | null;
  scoring_method: string;
  weather_risk: {
    level: AdvisoryRiskLevel;
    score: number | null;
    reasons: string[];
    advisory_factors: string[];
  };
  truck_compatibility: {
    status: RestrictionStatus;
    verification_status?: TruckVerificationStatus;
    eligible: boolean;
    verified_segments?: number;
    incompatible_segments?: number;
    unknown_segments?: number;
    total_segments?: number;
    violation_count: number;
    warning_count: number;
    compatible_count: number;
    unknown_count: number;
  };
  road_hazard_risk: {
    level: AdvisoryRiskLevel;
    status?: HazardVerificationStatus;
    hazard_count: number;
    unique_hazard_count?: number;
    sources?: string[];
    last_updated?: string | null;
    notice?: string;
    hazards: Array<RestrictionFinding | DetectedHazard>;
  };
  data_coverage: {
    status: "COMPLETE" | "PARTIAL" | "UNKNOWN";
    weather_available: boolean;
    restrictions_coverage: string;
    notice: string;
  };
  reasons: string[];
  warnings: string[];
  truck_certified: boolean;
  disclosure: string;
  attribution: string[];
}

export interface RestrictionFinding {
  source_id: string;
  source: string;
  attribution: string;
  restriction_type: string;
  status: RestrictionStatus;
  severity: string;
  road_name: string;
  latitude: number | null;
  longitude: number | null;
  distance_from_route_m: number | null;
  truck_value: number | null;
  limit_value: number | null;
  unit: string;
  message: string;
}

export interface RouteRestrictionEvaluation {
  route_id: string;
  route_name: string;
  status: RestrictionStatus;
  eligible_for_truck: boolean;
  data_coverage: "UNKNOWN" | "PARTIAL" | "COMPLETE";
  coverage_notice: string;
  attribution: string;
  violation_count: number;
  warning_count: number;
  compatible_count: number;
  unknown_count: number;
  findings: RestrictionFinding[];
}

export interface CheckpointWeather {
  wind_speed_mph: number;
  wind_gusts_mph: number;
  rain_in_hr: number;
  snowfall_in_hr: number;
  temperature_f: number;
  temperature_c: number;
  weather_code: number;
}

export interface CheckpointRisk {
  risk_level: RiskLevel;
  risk_score: number;
  color: string;
  reasons: string[];
}

export interface WeatherCheckpoint {
  checkpoint_index: number;
  mile_marker: number;
  latitude: number;
  longitude: number;
  eta_datetime: string;
  weather: CheckpointWeather;
  risk: CheckpointRisk;
}

export interface ColoredRouteSegment {
  segment_index: number;
  risk_level: RiskLevel;
  color: string;
  miles: number;
  geometry: GeoJsonLineString;
}

export interface RouteRiskSummary {
  overall_risk_level: RiskLevel;
  average_risk_score: number;
  severe_risk_miles: number;
  high_risk_miles: number;
  no_travel_miles: number;
  eligible: boolean;
  weather_eligible?: boolean;
  restriction_eligible?: boolean;
}

export interface AnalyzedRoute {
  route_id: string;
  route_name: string;
  distance_km: number;
  duration_seconds: number;
  duration_formatted: string;
  estimated_arrival_datetime: string;
  checkpoints: WeatherCheckpoint[];
  segments: ColoredRouteSegment[];
  risk_summary: RouteRiskSummary;
  restrictions?: RouteRestrictionEvaluation;
  risk_assessment?: RouteRiskAssessment;
  is_recommended_safe_route: boolean;
}

export interface RejectedRouteSummary {
  route_id: string;
  route_name: string;
  eligibility: "ELIGIBLE" | "INELIGIBLE";
  overall_risk_level: AdvisoryRiskLevel;
  reasons: string[];
}

export interface RankedRouteSummary {
  rank: number;
  route_id: string;
  route_name: string;
  eligibility: "ELIGIBLE" | "INELIGIBLE";
  overall_risk_level: AdvisoryRiskLevel;
  weather_level: AdvisoryRiskLevel;
  truck_status: RestrictionStatus;
  hazard_level: AdvisoryRiskLevel;
  data_coverage: "COMPLETE" | "PARTIAL" | "UNKNOWN";
  restrictions_coverage: string;
  risk_score: number | null;
  distance_km: number;
  duration_formatted: string;
}

export interface RouteSafetyRecommendation {
  recommended_route_id: string | null;
  route_name: string | null;
  recommendation_status?: "RECOMMENDED" | "RECOMMENDED_WITH_CAUTION" | "NO_SUITABLE_ROUTE";
  no_suitable_route?: boolean;
  confidence?: "HIGH" | "MEDIUM" | "LOW";
  data_coverage?: "COMPLETE" | "PARTIAL" | "UNKNOWN";
  ranking_score?: number | null;
  reason: string;
  selection_reasons?: string[];
  rejected_routes?: RejectedRouteSummary[];
  ranked_routes?: RankedRouteSummary[];
  warnings?: string[];
  unknown_info?: string[];
  ranking_criteria: string[];
}

export interface HeatmapHour {
  hour_offset: number;
  timestamp_utc: string;
  max_wind_gusts_mph: number;
  max_rain_in_hr: number;
  max_snowfall_in_hr: number;
  avg_temp_f: number;
}

export interface WeatherAnalyzeResponse {
  success: boolean;
  journey_id: string;
  interval_miles: 10 | 25 | 50;
  load_weight_lb: number;
  weather_provider?: string;
  fallback_used?: boolean;
  provider_status?: string;
  attribution?: string;
  routes: AnalyzedRoute[];
  recommendation: RouteSafetyRecommendation;
  heatmap_hours: HeatmapHour[];
}
