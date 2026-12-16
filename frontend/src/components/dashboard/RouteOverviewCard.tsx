import { Compass, Layers, Map as MapIcon, SlidersHorizontal } from "lucide-react";
import { Card } from "../common/Card";
import { EmptyState } from "../common/EmptyState";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge } from "../common/StatusBadge";

export function RouteOverviewCard() {
  return (
    <Card padding="lg" className="flex flex-col gap-4">
      <SectionHeader
        title="Route & Map Intelligence"
        subtitle="Interactive MapLibre GL JS canvas prepared for 3-route comparison, color-coded risk segments, and 0–48h weather heatmap."
        badge={<StatusBadge label="MapLibre Ready" tone="navy" />}
      />

      {/* Map container placeholder */}
      <div className="relative overflow-hidden rounded-xl border border-[#E2E8F0] bg-[#101B2D]">
        {/* Subtle coordinate grid backdrop */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{
            backgroundImage:
              "linear-gradient(to right, #36C5F0 1px, transparent 1px), linear-gradient(to bottom, #36C5F0 1px, transparent 1px)",
            backgroundSize: "36px 36px",
          }}
        />

        {/* Top map toolbar preview */}
        <div className="relative z-10 flex flex-wrap items-center justify-between gap-2 border-b border-white/10 bg-[#101B2D]/85 px-4 py-2.5 text-xs text-[#CBD5E1]">
          <div className="flex items-center gap-2">
            <MapIcon className="h-3.5 w-3.5 text-[#36C5F0]" aria-hidden="true" />
            <span className="font-medium text-white">
              Corridor Map Viewport
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded bg-white/10 px-2 py-0.5 text-[11px]">
              <Layers className="h-3 w-3 text-[#36C5F0]" aria-hidden="true" />
              10 / 25 / 50-mi Checkpoints
            </span>
            <span className="inline-flex items-center gap-1 rounded bg-white/10 px-2 py-0.5 text-[11px]">
              <SlidersHorizontal
                className="h-3 w-3 text-[#36C5F0]"
                aria-hidden="true"
              />
              0–48h Heatmap (Module 04)
            </span>
          </div>
        </div>

        {/* Empty state inside map frame */}
        <div className="relative z-10 p-6 sm:p-10">
          <EmptyState
            icon={<Compass className="h-6 w-6 text-[#0E6E91]" />}
            title="No Route Analysis Active Yet"
            description="Once Module 02–04 are connected, this interactive MapLibre GL JS viewport will render three HERE truck-aware route alternatives, color-coded weather risk segments (Low to No Travel), and checkpoint ETAs."
            className="border-white/20 bg-white/95"
          />
        </div>
      </div>
    </Card>
  );
}
