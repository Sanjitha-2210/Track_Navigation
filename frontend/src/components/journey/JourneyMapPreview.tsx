import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { MapPin, Map as MapIcon } from "lucide-react";
import type { SelectedLocation } from "../../types/location";
import { Card } from "../common/Card";
import { EmptyState } from "../common/EmptyState";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge } from "../common/StatusBadge";

export interface JourneyMapPreviewProps {
  origin: SelectedLocation | null;
  destination: SelectedLocation | null;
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

export function JourneyMapPreview({
  origin,
  destination,
}: JourneyMapPreviewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const [mapUnavailable, setMapUnavailable] = useState(false);

  const hasAnyLocation = origin !== null || destination !== null;

  useEffect(() => {
    const container = containerRef.current;
    if (!container || !hasAnyLocation) return;

    if (!mapRef.current) {
      try {
        const map = new maplibregl.Map({
          container,
          style: OSM_RASTER_STYLE,
          center: origin
            ? [origin.longitude, origin.latitude]
            : destination
              ? [destination.longitude, destination.latitude]
              : [-98.5795, 39.8283],
          zoom: 4,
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

    // Clear existing markers
    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    const bounds = new maplibregl.LngLatBounds();

    if (origin) {
      const originMarker = new maplibregl.Marker({ color: "#16A36A" })
        .setLngLat([origin.longitude, origin.latitude])
        .setPopup(
          new maplibregl.Popup({ offset: 20 }).setText(
            `Origin: ${origin.name}`
          )
        )
        .addTo(map);
      markersRef.current.push(originMarker);
      bounds.extend([origin.longitude, origin.latitude]);
    }

    if (destination) {
      const destMarker = new maplibregl.Marker({ color: "#E24B4B" })
        .setLngLat([destination.longitude, destination.latitude])
        .setPopup(
          new maplibregl.Popup({ offset: 20 }).setText(
            `Destination: ${destination.name}`
          )
        )
        .addTo(map);
      markersRef.current.push(destMarker);
      bounds.extend([destination.longitude, destination.latitude]);
    }

    if (origin && destination) {
      map.fitBounds(bounds, { padding: 64, maxZoom: 11, duration: 500 });
    } else if (origin) {
      map.flyTo({ center: [origin.longitude, origin.latitude], zoom: 9 });
    } else if (destination) {
      map.flyTo({
        center: [destination.longitude, destination.latitude],
        zoom: 9,
      });
    }

    const resizeObserver = new ResizeObserver(() => {
      map.resize();
    });
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
    };
  }, [origin, destination, hasAnyLocation]);

  useEffect(() => {
    if (!hasAnyLocation && mapRef.current) {
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];
      mapRef.current.remove();
      mapRef.current = null;
    }
  }, [hasAnyLocation]);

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
        title="Location Map Preview"
        subtitle="Displays verified origin and destination coordinates. Route polylines arrive in Module 03."
        badge={<StatusBadge label="MapLibre GL JS" tone="navy" />}
      />

      {!hasAnyLocation ? (
        <EmptyState
          icon={<MapIcon className="h-6 w-6 text-[#0E6E91]" />}
          title="Select Origin and Destination"
          description="Choose verified pickup and delivery locations from the search suggestions to preview their coordinates on the map."
        />
      ) : mapUnavailable ? (
        <div className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-5 text-xs text-[#475569]">
          <p className="font-semibold text-[#101B2D]">
            Interactive Map Unavailable in This Environment
          </p>
          <p className="mt-1">
            WebGL rendering is unavailable, but your verified coordinates are
            ready for validation:
          </p>
          <ul className="mt-2 space-y-1 font-mono text-[11px]">
            {origin ? (
              <li>
                Origin: {origin.name} ({origin.latitude.toFixed(4)},{" "}
                {origin.longitude.toFixed(4)})
              </li>
            ) : null}
            {destination ? (
              <li>
                Destination: {destination.name} (
                {destination.latitude.toFixed(4)},{" "}
                {destination.longitude.toFixed(4)})
              </li>
            ) : null}
          </ul>
        </div>
      ) : (
        <div className="space-y-2">
          <div
            ref={containerRef}
            aria-label="Origin and destination location preview map"
            className="h-72 w-full overflow-hidden rounded-xl border border-[#CBD5E1] bg-[#E2E8F0] sm:h-80"
          />
          <div className="flex flex-wrap items-center gap-4 text-xs text-[#475569]">
            {origin ? (
              <span className="inline-flex items-center gap-1.5">
                <MapPin className="h-3.5 w-3.5 text-[#16A36A]" aria-hidden="true" />
                <strong>Origin:</strong> {origin.name}
              </span>
            ) : null}
            {destination ? (
              <span className="inline-flex items-center gap-1.5">
                <MapPin className="h-3.5 w-3.5 text-[#E24B4B]" aria-hidden="true" />
                <strong>Destination:</strong> {destination.name}
              </span>
            ) : null}
          </div>
        </div>
      )}
    </Card>
  );
}
