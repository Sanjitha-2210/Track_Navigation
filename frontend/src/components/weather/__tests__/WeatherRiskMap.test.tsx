import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { SelectedLocation } from "../../../types/location";
import type { AnalyzedRoute } from "../../../types/weather";
import { WeatherRiskMap } from "../WeatherRiskMap";

const mockAddSource = vi.fn();
const mockAddLayer = vi.fn();
const mockFitBounds = vi.fn();
const mockZoomIn = vi.fn();
const mockZoomOut = vi.fn();
const mockMarkerAddTo = vi.fn();
const mockMarkerRemove = vi.fn();
const mockSetPopup = vi.fn();
const mockPopupSetText = vi.fn();

const eventHandlers: Record<string, Record<string, (e: unknown) => void>> = {};

vi.mock("maplibre-gl", () => {
  class MockMap {
    isStyleLoaded = () => true;
    once = vi.fn();
    getLayer = () => false;
    getSource = () => false;
    removeLayer = vi.fn();
    removeSource = vi.fn();
    addSource = mockAddSource;
    addLayer = mockAddLayer;
    fitBounds = mockFitBounds;
    zoomIn = mockZoomIn;
    zoomOut = mockZoomOut;
    resize = vi.fn();
    remove = vi.fn();
    getCanvas = () => ({ style: { cursor: "" } });
    on = (ev: string, layer: string, cb: (e: unknown) => void) => {
      eventHandlers[layer] = eventHandlers[layer] || {};
      eventHandlers[layer][ev] = cb;
    };
    off = vi.fn();
  }
  class MockMarker {
    setLngLat = () => this;
    setPopup = (p: unknown) => {
      mockSetPopup(p);
      return this;
    };
    addTo = () => {
      mockMarkerAddTo();
      return this;
    };
    remove = mockMarkerRemove;
  }
  class MockPopup {
    setText = (t: string) => {
      mockPopupSetText(t);
      return this;
    };
  }
  class MockLngLatBounds {
    extend = vi.fn();
  }
  return {
    default: {
      Map: MockMap,
      Marker: MockMarker,
      Popup: MockPopup,
      LngLatBounds: MockLngLatBounds,
    },
  };
});

const ORIGIN: SelectedLocation = {
  id: "o1",
  name: "Bengaluru",
  address: "Bengaluru",
  city: "Bengaluru",
  state: "KA",
  country: "India",
  latitude: 12.9716,
  longitude: 77.5946,
};

const DEST: SelectedLocation = {
  id: "d1",
  name: "Chennai",
  address: "Chennai",
  city: "Chennai",
  state: "TN",
  country: "India",
  latitude: 13.0827,
  longitude: 80.2707,
};

const ROUTES: AnalyzedRoute[] = [
  {
    route_id: "r1",
    route_name: "Route A",
    distance_km: 300,
    duration_seconds: 18000,
    duration_formatted: "5h",
    estimated_arrival_datetime: "2026-12-20T13:00:00+05:30",
    checkpoints: [
      {
        checkpoint_index: 0,
        mile_marker: 0,
        latitude: 12.9716,
        longitude: 77.5946,
        eta_datetime: "2026-12-20T08:00:00+05:30",
        weather: {
          wind_speed_mph: 10,
          wind_gusts_mph: undefined as unknown as number,
          rain_in_hr: 0,
          snowfall_in_hr: 0,
          temperature_f: 77,
          temperature_c: 25,
          weather_code: 0,
        },
        risk: { risk_level: "Low", risk_score: 10, color: "#16A36A", reasons: ["Clear"] },
      },
    ],
    segments: [
      {
        segment_index: 0,
        risk_level: "Low",
        color: "#16A36A",
        miles: 50,
        geometry: {
          type: "LineString",
          coordinates: [
            [77.5946, 12.9716],
            [78.5, 13.0],
          ],
        },
      },
    ],
    risk_summary: {
      overall_risk_level: "Low",
      average_risk_score: 10,
      severe_risk_miles: 0,
      high_risk_miles: 0,
      no_travel_miles: 0,
      eligible: false,
    },
    restrictions: {
      route_id: "r1",
      route_name: "Route A",
      status: "VIOLATION",
      eligible_for_truck: false,
      data_coverage: "PARTIAL",
      coverage_notice: "Height violation.",
      attribution: "© OpenStreetMap contributors (ODbL)",
      violation_count: 1,
      warning_count: 1,
      compatible_count: 0,
      unknown_count: 0,
      findings: [
        {
          source_id: "way/10",
          source: "osm_overpass",
          attribution: "© OpenStreetMap contributors (ODbL)",
          restriction_type: "MAX_HEIGHT",
          status: "VIOLATION",
          severity: "CRITICAL",
          road_name: "NH44",
          latitude: 12.98,
          longitude: 77.65,
          distance_from_route_m: 10,
          truck_value: 4.2,
          limit_value: 3.8,
          unit: "m",
          message: "Exceeds height limit.",
        },
        // Duplicate finding should be deduplicated
        {
          source_id: "way/10",
          source: "osm_overpass",
          attribution: "© OpenStreetMap contributors (ODbL)",
          restriction_type: "MAX_HEIGHT",
          status: "VIOLATION",
          severity: "CRITICAL",
          road_name: "NH44",
          latitude: 12.98,
          longitude: 77.65,
          distance_from_route_m: 10,
          truck_value: 4.2,
          limit_value: 3.8,
          unit: "m",
          message: "Exceeds height limit.",
        },
        {
          source_id: "way/11",
          source: "osm_overpass",
          attribution: "© OpenStreetMap contributors (ODbL)",
          restriction_type: "NARROW_ROAD",
          status: "WARNING",
          severity: "MODERATE",
          road_name: "Bypass",
          latitude: 12.99,
          longitude: 77.7,
          distance_from_route_m: 15,
          truck_value: null,
          limit_value: null,
          unit: "",
          message: "Narrow road.",
        },
      ],
    },
    risk_assessment: {
      overall_risk_level: "CRITICAL",
      eligibility: "INELIGIBLE",
      risk_score: 100,
      scoring_method: "weighted",
      weather_risk: { level: "LOW", score: 10, reasons: ["Clear"], advisory_factors: [] },
      truck_compatibility: {
        status: "VIOLATION",
        eligible: false,
        violation_count: 1,
        warning_count: 1,
        compatible_count: 0,
        unknown_count: 0,
      },
      road_hazard_risk: { level: "MEDIUM", hazard_count: 1, hazards: [] },
      data_coverage: {
        status: "PARTIAL",
        weather_available: true,
        restrictions_coverage: "PARTIAL",
        notice: "Partial.",
      },
      reasons: ["Exceeds height limit."],
      warnings: ["Narrow road."],
      truck_certified: false,
      disclosure: "Not truck-certified.",
      attribution: ["Open-Meteo", "OSM"],
    },
    is_recommended_safe_route: false,
  },
  {
    route_id: "r2",
    route_name: "Route B",
    distance_km: 340,
    duration_seconds: 19200,
    duration_formatted: "5h 20m",
    estimated_arrival_datetime: "2026-12-20T13:20:00+05:30",
    checkpoints: [],
    // Missing/invalid geometry handled gracefully
    segments: [
      {
        segment_index: 0,
        risk_level: "Low",
        color: "#16A36A",
        miles: 50,
        geometry: { type: "LineString", coordinates: [] },
      },
    ],
    risk_summary: {
      overall_risk_level: "Low",
      average_risk_score: 10,
      severe_risk_miles: 0,
      high_risk_miles: 0,
      no_travel_miles: 0,
      eligible: true,
    },
    is_recommended_safe_route: true,
  },
];

describe("WeatherRiskMap", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (globalThis as unknown as { ResizeObserver: unknown }).ResizeObserver = class {
      observe = vi.fn();
      disconnect = vi.fn();
    };
  });

  it("renders multi-route layers, deduplicated markers, controls, and attributions", async () => {
    const user = userEvent.setup();
    const onSelectRoute = vi.fn();

    render(
      <WeatherRiskMap
        origin={ORIGIN}
        destination={DEST}
        route={ROUTES[0]}
        routes={ROUTES}
        recommendedRouteId="r2"
        onSelectRoute={onSelectRoute}
      />
    );

    // 3 layers added: eligible alternatives, ineligible dashed alternatives, selected segments
    expect(mockAddLayer).toHaveBeenCalledTimes(3);
    // 1 weather + 1 deduplicated restriction + 1 hazard = 3 markers
    expect(mockMarkerAddTo).toHaveBeenCalledTimes(3);
    // Missing wind_gusts_mph shown as Unavailable
    expect(mockPopupSetText).toHaveBeenCalledWith(expect.stringContaining("Wind: Unavailable"));

    // Route click triggers selection synchronization
    eventHandlers["route-alternatives-layer"]?.click?.({
      features: [{ properties: { route_id: "r2" } }],
    });
    expect(onSelectRoute).toHaveBeenCalledWith("r2");

    // Controls work
    await user.click(screen.getByRole("button", { name: "Zoom in" }));
    expect(mockZoomIn).toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Zoom out" }));
    expect(mockZoomOut).toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: /Fit All Routes/i }));
    await user.click(screen.getByRole("button", { name: /Fit Selected/i }));
    expect(mockFitBounds).toHaveBeenCalled();

    // Toggle markers off
    await user.click(screen.getByRole("button", { name: /Weather \(1\)/i }));
    await user.click(screen.getByRole("button", { name: /Restrictions \(1\)/i }));
    await user.click(screen.getByRole("button", { name: /Hazards \(1\)/i }));

    // Attributions and accessible legend
    expect(screen.getByText(/INELIGIBLE \(Dashed\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Weather data by Open-Meteo\.com/i)).toBeInTheDocument();
    expect(screen.getByText(/© OpenStreetMap contributors \(ODbL\)/i)).toBeInTheDocument();
  });
});
