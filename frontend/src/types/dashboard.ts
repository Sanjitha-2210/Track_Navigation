export type RiskLevel = "Low" | "Moderate" | "High" | "Severe" | "No Travel";

export type NavItemId =
  | "overview"
  | "truck-profiles"
  | "plan-journey"
  | "route-analysis"
  | "weather-intelligence"
  | "risk-analytics"
  | "settings";

export interface NavItem {
  id: NavItemId;
  label: string;
  path: string;
  comingSoon?: boolean;
  moduleTag?: string;
  description: string;
}

export interface SampleStat {
  id: string;
  label: string;
  value: string;
  sublabel: string;
  tone: "navy" | "cyan" | "warning" | "success";
}

export interface SampleWeatherMetric {
  id: "wind" | "rain" | "snow" | "temperature";
  label: string;
  value: string;
  thresholdNote: string;
  riskLevel: RiskLevel;
  sampleLocation: string;
}

export interface SampleJourneyActivity {
  id: string;
  corridor: string;
  loadWeight: string;
  distance: string;
  eta: string;
  riskLevel: RiskLevel;
  statusNote: string;
}
