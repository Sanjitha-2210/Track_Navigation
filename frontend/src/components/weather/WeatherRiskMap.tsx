import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import {
  AlertTriangle,
  CloudSun,
  Crosshair,
  Maximize2,
  RotateCcw,
  ShieldAlert,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { SelectedLocation } from "../../types/location";
import type { AdvisoryRiskLevel, AnalyzedRoute, RestrictionFinding } from "../../types/weather";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge } from "../common/StatusBadge";

export interface WeatherRiskMapProps {
  origin: SelectedLocation;
  destination: SelectedLocation;
  route: AnalyzedRoute;
  routes?: AnalyzedRoute[];
  recommendedRouteId?: string | null;
  onSelectRoute?: (routeId: string) => void;
}

const OSM_RASTER_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: "raster",
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      attribution: "© OpenStreetMap contributors (ODbL)",
    },
  },
  layers: [
    {
      id: "osm-tiles",
      type: "raster",
      source: "osm",
      minzoom: 0,
      maxzoom: 19,
    },
  ],
};

const ASSESSMENT_RISK_COLORS: Record<AdvisoryRiskLevel, string> = {
  LOW: "#16A36A",
  MEDIUM: "#F2A93B",
  HIGH: "#EA580C",
  CRITICAL: "#E24B4B",
  UNKNOWN: "#64748B",
};

const RISK_LEGEND = [
  { label: "LOW", color: "#16A36A", pattern: "Solid" },
  { label: "MEDIUM", color: "#F2A93B", pattern: "Solid" },
  { label: "HIGH", color: "#EA580C", pattern: "Solid" },
  { label: "CRITICAL", color: "#E24B4B", pattern: "Solid" },
  { label: "UNKNOWN", color: "#64748B", pattern: "Grey" },
  { label: "INELIGIBLE", color: "#E24B4B", pattern: "Dashed" },
] as const;

const HAZARD_TYPES = new Set([
  "NARROW_ROAD",
  "UNPAVED_SURFACE",
  "HAZARD",
  "HGV_DESTINATION_ONLY",
  "LOW_CLEARANCE_BRIDGE",
]);

function isValidCoordPair(pt: unknown): pt is [number, number] {
  return (
    Array.isArray(pt) &&
    pt.length >= 2 &&
    typeof pt[0] === "number" &&
    typeof pt[1] === "number" &&
    Number.isFinite(pt[0]) &&
    Number.isFinite(pt[1])
  );
}

function getRouteRiskColor(r: AnalyzedRoute): string {
  const level = r.risk_assessment?.overall_risk_level;
  if (level && level in ASSESSMENT_RISK_COLORS) {
    return ASSESSMENT_RISK_COLORS[level];
  }
  return r.risk_summary.eligible ? "#16A36A" : "#E24B4B";
}

function deduplicateFindings(findings: RestrictionFinding[]): RestrictionFinding[] {
  const seen = new Set<string>();
  const unique: RestrictionFinding[] = [];
  for (const f of findings) {
    if (f.latitude == null || f.longitude == null) continue;
    const key = `${f.source_id}:${f.restriction_type}`;
    if (seen.has(key)) continue;
    seen.add(key);
    unique.push(f);
  }
  return unique;
}

export function WeatherRiskMap({
  origin,
  destination,
  route,
  routes,
  recommendedRouteId,
  onSelectRoute,
}: WeatherRiskMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const [mapUnavailable, setMapUnavailable] = useState(false);

  const [showWeatherMarkers, setShowWeatherMarkers] = useState(true);
  const [showRestrictionMarkers, setShowRestrictionMarkers] = useState(true);
  const [showHazardMarkers, setShowHazardMarkers] = useState(true);

  const allRoutes = useMemo(
    () => (routes && routes.length > 0 ? routes : [route]),
    [routes, route]
  );

  const uniqueFindings = useMemo(
    () => deduplicateFindings(route.restrictions?.findings ?? []),
    [route.restrictions?.findings]
  );

  const restrictionMarkers = useMemo(
    () => uniqueFindings.filter((f) => !HAZARD_TYPES.has(f.restriction_type)),
    [uniqueFindings]
  );

  const hazardMarkers = useMemo(
    () => uniqueFindings.filter((f) => HAZARD_TYPES.has(f.restriction_type)),
    [uniqueFindings]
  );

  const computeBounds = useCallback(
    (targetRoutes: AnalyzedRoute[]) => {
      const bounds = new maplibregl.LngLatBounds();
      bounds.extend([origin.longitude, origin.latitude]);
      bounds.extend([destination.longitude, destination.latitude]);
      for (const r of targetRoutes) {
        for (const seg of r.segments ?? []) {
          for (const pt of seg.geometry?.coordinates ?? []) {
            if (isValidCoordPair(pt)) bounds.extend(pt);
          }
        }
        for (const cp of r.checkpoints ?? []) {
          if (Number.isFinite(cp.longitude) && Number.isFinite(cp.latitude)) {
            bounds.extend([cp.longitude, cp.latitude]);
          }
        }
      }
      return bounds;
    },
    [origin.latitude, origin.longitude, destination.latitude, destination.longitude]
  );

  const fitAllRoutes = useCallback(() => {
    const map = mapRef.current;
    if (!map) return;
    map.fitBounds(computeBounds(allRoutes), { padding: 52, maxZoom: 11, duration: 350 });
  }, [allRoutes, computeBounds]);

  const fitSelectedRoute = useCallback(() => {
    const map = mapRef.current;
    if (!map) return;
    map.fitBounds(computeBounds([route]), { padding: 52, maxZoom: 12, duration: 350 });
  }, [route, computeBounds]);

  const resetView = useCallback(() => {
    fitAllRoutes();
  }, [fitAllRoutes]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    if (!mapRef.current) {
      try {
        const map = new maplibregl.Map({
          container,
          style: OSM_RASTER_STYLE,
          center: [origin.longitude, origin.latitude],
          zoom: 5,
        });
        mapRef.current = map;
      } catch {
        setMapUnavailable(true);
        return;
      }
    }

    const map = mapRef.current;
    if (!map) return;

    const handleRouteClick = (e: maplibregl.MapLayerMouseEvent) => {
      const clickedId = e.features?.[0]?.properties?.route_id;
      if (typeof clickedId === "string" && onSelectRoute) {
        onSelectRoute(clickedId);
      }
    };
    const handleMouseEnter = () => {
      map.getCanvas().style.cursor = "pointer";
    };
    const handleMouseLeave = () => {
      map.getCanvas().style.cursor = "";
    };

    const renderMapLayers = () => {
      const layersToClean = [
        "route-selected-segments-layer",
        "route-alternatives-ineligible-layer",
        "route-alternatives-layer",
      ];
      const sourcesToClean = ["route-selected-segments", "route-alternatives"];

      for (const lid of layersToClean) {
        if (map.getLayer(lid)) {
          map.off("click", lid, handleRouteClick);
          map.off("mouseenter", lid, handleMouseEnter);
          map.off("mouseleave", lid, handleMouseLeave);
          map.removeLayer(lid);
        }
      }
      for (const sid of sourcesToClean) {
        if (map.getSource(sid)) map.removeSource(sid);
      }

      // 1. All candidate routes (risk-colored + dashed if ineligible)
      const altFeatures: GeoJSON.Feature<GeoJSON.LineString>[] = [];
      for (const r of allRoutes) {
        const isEligible =
          r.risk_assessment?.eligibility !== "INELIGIBLE" && r.risk_summary.eligible;
        const isSelected = r.route_id === route.route_id;
        const isRecommended = r.route_id === recommendedRouteId || r.is_recommended_safe_route;
        const routeColor = getRouteRiskColor(r);

        for (const seg of r.segments ?? []) {
          const coords = (seg.geometry?.coordinates ?? []).filter(isValidCoordPair);
          if (coords.length < 2) continue;
          altFeatures.push({
            type: "Feature",
            properties: {
              route_id: r.route_id,
              color: routeColor,
              eligible: isEligible,
              selected: isSelected,
              recommended: isRecommended,
            },
            geometry: { type: "LineString", coordinates: coords },
          });
        }
      }

      map.addSource("route-alternatives", {
        type: "geojson",
        data: { type: "FeatureCollection", features: altFeatures },
      });

      map.addLayer({
        id: "route-alternatives-layer",
        type: "line",
        source: "route-alternatives",
        filter: ["==", ["get", "eligible"], true],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": ["get", "color"],
          "line-width": ["case", ["get", "recommended"], 7, ["get", "selected"], 6, 4],
          "line-opacity": ["case", ["get", "selected"], 0.95, 0.55],
        },
      });

      map.addLayer({
        id: "route-alternatives-ineligible-layer",
        type: "line",
        source: "route-alternatives",
        filter: ["==", ["get", "eligible"], false],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#E24B4B",
          "line-width": ["case", ["get", "selected"], 5, 4],
          "line-opacity": 0.6,
          "line-dasharray": [2, 2],
        },
      });

      // 2. Selected route weather segment overlay
      const selectedFeatures: GeoJSON.Feature<GeoJSON.LineString>[] = [];
      for (const seg of route.segments ?? []) {
        const coords = (seg.geometry?.coordinates ?? []).filter(isValidCoordPair);
        if (coords.length < 2) continue;
        selectedFeatures.push({
          type: "Feature",
          properties: {
            route_id: route.route_id,
            color: seg.color || getRouteRiskColor(route),
          },
          geometry: { type: "LineString", coordinates: coords },
        });
      }

      map.addSource("route-selected-segments", {
        type: "geojson",
        data: { type: "FeatureCollection", features: selectedFeatures },
      });

      map.addLayer({
        id: "route-selected-segments-layer",
        type: "line",
        source: "route-selected-segments",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": ["get", "color"],
          "line-width": 6,
          "line-opacity": 0.95,
        },
      });

      for (const lid of layersToClean) {
        map.on("click", lid, handleRouteClick);
        map.on("mouseenter", lid, handleMouseEnter);
        map.on("mouseleave", lid, handleMouseLeave);
      }

      // 3. Markers (weather checkpoints, truck restrictions, road hazards)
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];

      if (showWeatherMarkers) {
        for (const cp of route.checkpoints ?? []) {
          if (!Number.isFinite(cp.latitude) || !Number.isFinite(cp.longitude)) continue;
          const el = document.createElement("div");
          el.style.width = "12px";
          el.style.height = "12px";
          el.style.borderRadius = "9999px";
          el.style.backgroundColor = cp.risk?.color || "#64748B";
          el.style.border = "2px solid #FFFFFF";
          el.style.boxShadow = "0 1px 3px rgba(0,0,0,0.35)";
          el.title = `Weather Mile ${cp.mile_marker}`;

          const w = cp.weather;
          const tempText =
            w && typeof w.temperature_f === "number" ? `${w.temperature_f}°F` : "Unavailable";
          const rainText =
            w && typeof w.rain_in_hr === "number" ? `${w.rain_in_hr} in/hr` : "Unavailable";
          const windText =
            w && typeof w.wind_gusts_mph === "number"
              ? `${w.wind_gusts_mph} mph`
              : "Unavailable";
          const reasonsText = (cp.risk?.reasons ?? []).join("; ") || "No reasons";
          const popupText = `Mile ${cp.mile_marker} (${cp.eta_datetime}) | ${cp.risk?.risk_level ?? "UNKNOWN"} | Temp: ${tempText} | Rain: ${rainText} | Wind: ${windText} | ${reasonsText}`;

          const marker = new maplibregl.Marker({ element: el })
            .setLngLat([cp.longitude, cp.latitude])
            .setPopup(new maplibregl.Popup({ offset: 12 }).setText(popupText))
            .addTo(map);
          markersRef.current.push(marker);
        }
      }

      if (showRestrictionMarkers) {
        for (const f of restrictionMarkers) {
          if (f.latitude == null || f.longitude == null) continue;
          const el = document.createElement("div");
          el.style.width = "14px";
          el.style.height = "14px";
          el.style.borderRadius = "3px";
          el.style.backgroundColor =
            f.status === "VIOLATION" ? "#DC2626" : f.status === "COMPATIBLE" ? "#16A36A" : "#64748B";
          el.style.border = "2px solid #FFFFFF";
          el.title = `${f.restriction_type} (${f.status})`;

          const limitStr = f.limit_value != null ? `${f.limit_value} ${f.unit}` : "N/A";
          const truckStr = f.truck_value != null ? `${f.truck_value} ${f.unit}` : "N/A";
          const popupText = `[${f.status}] ${f.restriction_type} on ${f.road_name} | Limit: ${limitStr} | Truck: ${truckStr} | ${f.message} (${f.source_id} · ${f.attribution})`;

          const marker = new maplibregl.Marker({ element: el })
            .setLngLat([f.longitude, f.latitude])
            .setPopup(new maplibregl.Popup({ offset: 12 }).setText(popupText))
            .addTo(map);
          markersRef.current.push(marker);
        }
      }

      if (showHazardMarkers) {
        for (const f of hazardMarkers) {
          if (f.latitude == null || f.longitude == null) continue;
          const el = document.createElement("div");
          el.style.width = "14px";
          el.style.height = "14px";
          el.style.borderRadius = "9999px";
          el.style.backgroundColor = f.status === "VIOLATION" ? "#DC2626" : "#D97706";
          el.style.border = "2px solid #FFFFFF";
          el.title = `Hazard: ${f.restriction_type}`;

          const popupText = `[${f.severity}] ${f.restriction_type} on ${f.road_name} | ${f.message} (${f.source_id} · ${f.attribution})`;

          const marker = new maplibregl.Marker({ element: el })
            .setLngLat([f.longitude, f.latitude])
            .setPopup(new maplibregl.Popup({ offset: 12 }).setText(popupText))
            .addTo(map);
          markersRef.current.push(marker);
        }
      }

      map.fitBounds(computeBounds(allRoutes), { padding: 52, maxZoom: 11, duration: 400 });
    };

    if (map.isStyleLoaded()) {
      renderMapLayers();
    } else {
      map.once("load", renderMapLayers);
    }

    const resizeObserver = new ResizeObserver(() => {
      map.resize();
    });
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
      for (const lid of [
        "route-selected-segments-layer",
        "route-alternatives-ineligible-layer",
        "route-alternatives-layer",
      ]) {
        if (map.getLayer(lid)) {
          map.off("click", lid, handleRouteClick);
          map.off("mouseenter", lid, handleMouseEnter);
          map.off("mouseleave", lid, handleMouseLeave);
        }
      }
    };
  }, [
    origin,
    destination,
    route,
    allRoutes,
    recommendedRouteId,
    onSelectRoute,
    showWeatherMarkers,
    showRestrictionMarkers,
    showHazardMarkers,
    restrictionMarkers,
    hazardMarkers,
    computeBounds,
  ]);

  useEffect(() => {
    return () => {
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);

  return (
    <Card padding="lg" className="space-y-4">
      <SectionHeader
        title={`Interactive Multi-Route Risk Map — ${route.route_name}`}
        subtitle="Click any route line or marker to inspect weather checkpoints, truck restrictions, and road hazards."
        badge={<StatusBadge label="MapLibre + Open-Meteo + OSM" tone="navy" />}
      />

      {/* Map Controls & Layer Toggles */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-2 text-xs">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            aria-label="Zoom in"
            onClick={() => mapRef.current?.zoomIn()}
            className="inline-flex items-center gap-1 rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 font-medium text-[#101B2D] hover:bg-[#F1F5F9] cursor-pointer"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            aria-label="Zoom out"
            onClick={() => mapRef.current?.zoomOut()}
            className="inline-flex items-center gap-1 rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 font-medium text-[#101B2D] hover:bg-[#F1F5F9] cursor-pointer"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={fitAllRoutes}
            className="inline-flex items-center gap-1 rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 font-medium text-[#101B2D] hover:bg-[#F1F5F9] cursor-pointer"
          >
            <Maximize2 className="h-3.5 w-3.5" />
            Fit All Routes
          </button>
          <button
            type="button"
            onClick={fitSelectedRoute}
            className="inline-flex items-center gap-1 rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 font-medium text-[#101B2D] hover:bg-[#F1F5F9] cursor-pointer"
          >
            <Crosshair className="h-3.5 w-3.5" />
            Fit Selected
          </button>
          <button
            type="button"
            onClick={resetView}
            className="inline-flex items-center gap-1 rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 font-medium text-[#101B2D] hover:bg-[#F1F5F9] cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            aria-pressed={showWeatherMarkers}
            onClick={() => setShowWeatherMarkers((v) => !v)}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-semibold cursor-pointer ${
              showWeatherMarkers
                ? "bg-[#101B2D] text-white"
                : "border border-[#CBD5E1] bg-white text-[#475569]"
            }`}
          >
            <CloudSun className="h-3.5 w-3.5" />
            Weather ({route.checkpoints.length})
          </button>
          <button
            type="button"
            aria-pressed={showRestrictionMarkers}
            onClick={() => setShowRestrictionMarkers((v) => !v)}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-semibold cursor-pointer ${
              showRestrictionMarkers
                ? "bg-[#101B2D] text-white"
                : "border border-[#CBD5E1] bg-white text-[#475569]"
            }`}
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            Restrictions ({restrictionMarkers.length})
          </button>
          <button
            type="button"
            aria-pressed={showHazardMarkers}
            onClick={() => setShowHazardMarkers((v) => !v)}
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 font-semibold cursor-pointer ${
              showHazardMarkers
                ? "bg-[#101B2D] text-white"
                : "border border-[#CBD5E1] bg-white text-[#475569]"
            }`}
          >
            <AlertTriangle className="h-3.5 w-3.5" />
            Hazards ({hazardMarkers.length})
          </button>
        </div>
      </div>

      {mapUnavailable ? (
        <div className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-5 text-xs text-[#475569]">
          WebGL map rendering is unavailable in this environment, but all{" "}
          {route.checkpoints.length} weather checkpoints, {restrictionMarkers.length} truck
          restrictions, and {hazardMarkers.length} road hazards remain accessible below.
        </div>
      ) : (
        <div
          ref={containerRef}
          aria-label="Color-coded multi-route risk map"
          className="h-80 w-full overflow-hidden rounded-xl border border-[#CBD5E1] bg-[#E2E8F0] sm:h-[440px]"
        />
      )}

      {/* Accessible Legend + Attributions */}
      <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-[#475569]">
        <div className="flex flex-wrap items-center gap-3">
          {RISK_LEGEND.map((item) => (
            <span key={item.label} className="inline-flex items-center gap-1.5">
              <span
                className={`h-2.5 w-4 rounded-xs ${
                  item.pattern === "Dashed" ? "border border-dashed border-[#E24B4B]" : ""
                }`}
                style={{
                  backgroundColor: item.pattern === "Dashed" ? "transparent" : item.color,
                }}
                aria-hidden="true"
              />
              <span>
                {item.label} ({item.pattern})
              </span>
            </span>
          ))}
        </div>
        <div className="flex flex-wrap gap-3 text-[11px] font-medium text-[#64748B]">
          <a
            href="https://open-meteo.com/"
            target="_blank"
            rel="noopener noreferrer"
            className="underline hover:text-[#101B2D]"
          >
            Weather data by Open-Meteo.com (CC BY 4.0)
          </a>
          <a
            href="https://www.openstreetmap.org/copyright"
            target="_blank"
            rel="noopener noreferrer"
            className="underline hover:text-[#101B2D]"
          >
            © OpenStreetMap contributors (ODbL)
          </a>
        </div>
      </div>
    </Card>
  );
}
