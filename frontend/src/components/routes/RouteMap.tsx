import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import type { SelectedLocation } from "../../types/location";
import type { RouteOption } from "../../types/route";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge } from "../common/StatusBadge";
import { getRouteColor, RouteLegend } from "./RouteLegend";

export interface RouteMapProps {
  origin: SelectedLocation;
  destination: SelectedLocation;
  routes: RouteOption[];
  selectedRouteId: string | null;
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

export function RouteMap({
  origin,
  destination,
  routes,
  selectedRouteId,
}: RouteMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const [mapUnavailable, setMapUnavailable] = useState(false);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || routes.length === 0) return;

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

    const renderRoutesOnMap = () => {
      // Remove existing route layers/sources
      for (let i = 0; i < 3; i++) {
        const layerId = `route-layer-${i}`;
        const sourceId = `route-source-${i}`;
        if (map.getLayer(layerId)) map.removeLayer(layerId);
        if (map.getSource(sourceId)) map.removeSource(sourceId);
      }

      // Render unselected routes first, then selected route on top
      const ordered = [
        ...routes
          .map((r, i) => ({ route: r, index: i }))
          .filter((item) => item.route.route_id !== selectedRouteId),
        ...routes
          .map((r, i) => ({ route: r, index: i }))
          .filter((item) => item.route.route_id === selectedRouteId),
      ];

      const bounds = new maplibregl.LngLatBounds();
      bounds.extend([origin.longitude, origin.latitude]);
      bounds.extend([destination.longitude, destination.latitude]);

      for (const { route, index } of ordered) {
        const sourceId = `route-source-${index}`;
        const layerId = `route-layer-${index}`;
        const isSelected = route.route_id === selectedRouteId;

        map.addSource(sourceId, {
          type: "geojson",
          data: {
            type: "Feature",
            properties: { routeId: route.route_id },
            geometry: route.geometry,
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
            "line-color": getRouteColor(index),
            "line-width": isSelected ? 6 : 3.5,
            "line-opacity": isSelected ? 0.95 : 0.45,
          },
        });

        for (const coord of route.geometry.coordinates) {
          bounds.extend(coord);
        }
      }

      // Reset markers
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];

      const originMarker = new maplibregl.Marker({ color: "#16A36A" })
        .setLngLat([origin.longitude, origin.latitude])
        .setPopup(new maplibregl.Popup({ offset: 20 }).setText(`Origin: ${origin.name}`))
        .addTo(map);

      const destMarker = new maplibregl.Marker({ color: "#E24B4B" })
        .setLngLat([destination.longitude, destination.latitude])
        .setPopup(new maplibregl.Popup({ offset: 20 }).setText(`Destination: ${destination.name}`))
        .addTo(map);

      markersRef.current.push(originMarker, destMarker);
      map.fitBounds(bounds, { padding: 56, maxZoom: 11, duration: 400 });
    };

    if (map.isStyleLoaded()) {
      renderRoutesOnMap();
    } else {
      map.once("load", renderRoutesOnMap);
    }

    const resizeObserver = new ResizeObserver(() => {
      map.resize();
    });
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
    };
  }, [origin, destination, routes, selectedRouteId]);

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
        title="Interactive Route Map"
        subtitle="Real OSRM GeoJSON route geometries. Select a route card to highlight its corridor."
        badge={<StatusBadge label="OSRM + MapLibre" tone="navy" />}
      />

      {mapUnavailable ? (
        <div className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-5 text-xs text-[#475569]">
          <p className="font-semibold text-[#101B2D]">
            Interactive Map Unavailable in This Environment
          </p>
          <p className="mt-1">
            WebGL rendering is unavailable, but all {routes.length} generated
            routes are ready for comparison below.
          </p>
        </div>
      ) : (
        <div
          ref={containerRef}
          aria-label="Multi-route comparison map"
          className="h-80 w-full overflow-hidden rounded-xl border border-[#CBD5E1] bg-[#E2E8F0] sm:h-[420px]"
        />
      )}

      <RouteLegend routes={routes} selectedRouteId={selectedRouteId} />
    </Card>
  );
}
