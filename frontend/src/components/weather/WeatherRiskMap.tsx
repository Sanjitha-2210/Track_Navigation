import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import type { SelectedLocation } from "../../types/location";
import type { AnalyzedRoute } from "../../types/weather";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge } from "../common/StatusBadge";

export interface WeatherRiskMapProps {
  origin: SelectedLocation;
  destination: SelectedLocation;
  route: AnalyzedRoute;
}

const OSM_RASTER_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: "raster",
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      attribution: "© OpenStreetMap contributors",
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

const RISK_LEGEND = [
  { label: "Low", color: "#16A36A" },
  { label: "Moderate", color: "#F2A93B" },
  { label: "High", color: "#EA580C" },
  { label: "Severe", color: "#E24B4B" },
  { label: "No Travel", color: "#7F1D1D" },
] as const;

export function WeatherRiskMap({
  origin,
  destination,
  route,
}: WeatherRiskMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const [mapUnavailable, setMapUnavailable] = useState(false);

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
        map.addControl(new maplibregl.NavigationControl(), "top-right");
        mapRef.current = map;
      } catch {
        setMapUnavailable(true);
        return;
      }
    }

    const map = mapRef.current;
    if (!map) return;

    const renderRiskSegments = () => {
      const sourceId = "weather-risk-segments";
      const layerId = "weather-risk-segments-layer";

      if (map.getLayer(layerId)) map.removeLayer(layerId);
      if (map.getSource(sourceId)) map.removeSource(sourceId);

      const features = route.segments.map((seg) => ({
        type: "Feature" as const,
        properties: {
          color: seg.color,
          risk_level: seg.risk_level,
          miles: seg.miles,
        },
        geometry: seg.geometry,
      }));

      map.addSource(sourceId, {
        type: "geojson",
        data: {
          type: "FeatureCollection",
          features,
        },
      });

      map.addLayer({
        id: layerId,
        type: "line",
        source: sourceId,
        layout: {
          "line-join": "round",
          "line-cap": "round",
        },
        paint: {
          "line-color": ["get", "color"],
          "line-width": 6,
          "line-opacity": 0.92,
        },
      });

      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];

      const bounds = new maplibregl.LngLatBounds();
      bounds.extend([origin.longitude, origin.latitude]);
      bounds.extend([destination.longitude, destination.latitude]);

      for (const cp of route.checkpoints) {
        const el = document.createElement("div");
        el.style.width = "12px";
        el.style.height = "12px";
        el.style.borderRadius = "9999px";
        el.style.backgroundColor = cp.risk.color;
        el.style.border = "2px solid #FFFFFF";
        el.style.boxShadow = "0 1px 3px rgba(0,0,0,0.35)";

        const popupText = `Mile ${cp.mile_marker}: ${cp.risk.risk_level} Risk | Wind ${cp.weather.wind_gusts_mph} mph | Rain ${cp.weather.rain_in_hr} in/hr | Temp ${cp.weather.temperature_f}°F`;

        const marker = new maplibregl.Marker({ element: el })
          .setLngLat([cp.longitude, cp.latitude])
          .setPopup(new maplibregl.Popup({ offset: 12 }).setText(popupText))
          .addTo(map);

        markersRef.current.push(marker);
        bounds.extend([cp.longitude, cp.latitude]);
      }

      map.fitBounds(bounds, { padding: 52, maxZoom: 11, duration: 400 });
    };

    if (map.isStyleLoaded()) {
      renderRiskSegments();
    } else {
      map.once("load", renderRiskSegments);
    }

    const resizeObserver = new ResizeObserver(() => {
      map.resize();
    });
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
    };
  }, [origin, destination, route]);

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
        title={`Color-Coded Risk Map — ${route.route_name}`}
        subtitle="Click any checkpoint dot to inspect forecasted wind, precipitation, temperature, and risk."
        badge={<StatusBadge label="Open-Meteo + MapLibre" tone="navy" />}
      />

      {mapUnavailable ? (
        <div className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-5 text-xs text-[#475569]">
          WebGL map rendering is unavailable in this environment, but all{" "}
          {route.checkpoints.length} checkpoints are listed below.
        </div>
      ) : (
        <div
          ref={containerRef}
          aria-label="Color-coded weather risk segment map"
          className="h-80 w-full overflow-hidden rounded-xl border border-[#CBD5E1] bg-[#E2E8F0] sm:h-[400px]"
        />
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-[#475569]">
        <div className="flex flex-wrap items-center gap-3">
          {RISK_LEGEND.map((item) => (
            <span key={item.label} className="inline-flex items-center gap-1.5">
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: item.color }}
                aria-hidden="true"
              />
              <span>{item.label}</span>
            </span>
          ))}
        </div>
        <a
          href="https://open-meteo.com/"
          target="_blank"
          rel="noopener noreferrer"
          className="text-[11px] font-medium text-[#64748B] underline hover:text-[#101B2D]"
        >
          Weather data by Open-Meteo.com (CC BY 4.0)
        </a>
      </div>
    </Card>
  );
}
