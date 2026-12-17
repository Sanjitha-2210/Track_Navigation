import type {
  NavItem,
  SampleJourneyActivity,
  SampleStat,
  SampleWeatherMetric,
} from "../types/dashboard";

export const NAV_ITEMS: NavItem[] = [
  {
    id: "overview",
    label: "Overview",
    path: "/",
    description: "Platform summary, system health, and Module 01 workspace.",
  },
  {
    id: "truck-profiles",
    label: "Truck Profiles",
    path: "/truck-profiles",
    description:
      "Save, edit, and manage reusable fleet truck dimensions, weights, and axle specs.",
  },
  {
    id: "plan-journey",
    label: "Plan a Journey",
    path: "/plan-journey",
    description:
      "Origin/destination geocoding, departure scheduling, and truck load weight configuration.",
  },
  {
    id: "route-analysis",
    label: "Route Analysis",
    path: "/route-analysis",
    description:
      "Three OSRM alternative routes with distance, duration, ETA, and MapLibre comparison.",
  },
  {
    id: "weather-intelligence",
    label: "Weather Intelligence",
    path: "/weather-intelligence",
    description:
      "Open-Meteo hourly wind, rainfall, snowfall, and 0–48 hour forecast heatmap slider.",
  },
  {
    id: "risk-analytics",
    label: "Risk Analytics",
    path: "/risk-analytics",
    description:
      "Load-dependent safety thresholds, risk scoring, and priority-based route recommendations.",
  },
  {
    id: "settings",
    label: "Settings",
    path: "/settings",
    comingSoon: true,
    moduleTag: "Module 05",
    description:
      "Checkpoint intervals, truck profile defaults, and alert threshold preferences.",
  },
];

export const SAMPLE_STATS: SampleStat[] = [
  {
    id: "routes-analyzed",
    label: "Routes Analyzed",
    value: "148",
    sublabel: "Sample demo metric · 3-route evaluations",
    tone: "navy",
  },
  {
    id: "weather-checkpoints",
    label: "Weather Checkpoints",
    value: "1,920",
    sublabel: "Sample demo metric · 25-mi interval avg",
    tone: "cyan",
  },
  {
    id: "high-risk-alerts",
    label: "High-Risk Alerts",
    value: "19",
    sublabel: "Sample demo metric · Crosswind & snow flags",
    tone: "warning",
  },
  {
    id: "safe-journeys",
    label: "Safe Journeys",
    value: "94.6%",
    sublabel: "Sample demo metric · Low/Moderate corridors",
    tone: "success",
  },
];

export const SAMPLE_WEATHER_METRICS: SampleWeatherMetric[] = [
  {
    id: "wind",
    label: "Crosswind Gusts",
    value: "28 mph",
    thresholdNote: "Sample · Light-load threshold: 35 mph",
    riskLevel: "Moderate",
    sampleLocation: "I-80 Corridor (Sample)",
  },
  {
    id: "rain",
    label: "Rainfall Intensity",
    value: "0.12 in/hr",
    thresholdNote: "Sample · Wet braking & hydroplane watch",
    riskLevel: "Low",
    sampleLocation: "I-70 East (Sample)",
  },
  {
    id: "snow",
    label: "Snowfall Rate",
    value: "0.8 in/hr",
    thresholdNote: "Sample · Elevated grade traction alert",
    riskLevel: "High",
    sampleLocation: "I-90 Pass (Sample)",
  },
  {
    id: "temperature",
    label: "Surface Temp",
    value: "34 °F",
    thresholdNote: "Sample · Near-freezing bridge deck watch",
    riskLevel: "Moderate",
    sampleLocation: "I-35 North (Sample)",
  },
];

export const SAMPLE_RECENT_ACTIVITIES: SampleJourneyActivity[] = [
  {
    id: "act-1",
    corridor: "Chicago, IL → Denver, CO",
    loadWeight: "42,000 lbs",
    distance: "1,004 mi",
    eta: "15h 40m",
    riskLevel: "Moderate",
    statusNote: "Sample corridor · Moderate crosswinds on I-80",
  },
  {
    id: "act-2",
    corridor: "Dallas, TX → Atlanta, GA",
    loadWeight: "68,000 lbs",
    distance: "782 mi",
    eta: "12h 10m",
    riskLevel: "Low",
    statusNote: "Sample corridor · Clear visibility along I-20",
  },
  {
    id: "act-3",
    corridor: "Salt Lake City, UT → Bozeman, MT",
    loadWeight: "24,000 lbs",
    distance: "412 mi",
    eta: "6h 55m",
    riskLevel: "High",
    statusNote: "Sample corridor · Light load + high snow gusts",
  },
];
