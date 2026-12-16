import type { GeoJsonLineString } from "./route";

export type RiskLevel = "Low" | "Moderate" | "High" | "Severe" | "No Travel";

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
  is_recommended_safe_route: boolean;
}

export interface RouteSafetyRecommendation {
  recommended_route_id: string | null;
  route_name: string | null;
  reason: string;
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
  routes: AnalyzedRoute[];
  recommendation: RouteSafetyRecommendation;
  heatmap_hours: HeatmapHour[];
}
