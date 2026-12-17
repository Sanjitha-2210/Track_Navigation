import { CheckCircle2, ChevronDown, ChevronUp, Clock, Compass } from "lucide-react";
import type { RouteOption } from "../../types/route";
import { Button } from "../common/Button";
import { StatusBadge } from "../common/StatusBadge";
import { RouteDetails } from "./RouteDetails";
import { getRouteColor } from "./RouteLegend";

export interface RouteOptionCardProps {
  route: RouteOption;
  index: number;
  isSelected: boolean;
  isExpanded: boolean;
  onSelect: () => void;
  onToggleExpand: () => void;
}

export function RouteOptionCard({
  route,
  index,
  isSelected,
  isExpanded,
  onSelect,
  onToggleExpand,
}: RouteOptionCardProps) {
  const etaFormatted = new Date(route.estimated_arrival_datetime).toLocaleString(
    undefined,
    {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }
  );

  const deltaDistText =
    route.delta_distance_km === 0
      ? "Shortest distance"
      : `+${route.delta_distance_km} km vs shortest`;

  const deltaDurText =
    route.delta_duration_minutes === 0
      ? "Fastest travel time"
      : `+${Math.round(route.delta_duration_minutes)}m vs fastest`;

  return (
    <article
      className={`rounded-xl border bg-white p-4 transition-all ${
        isSelected
          ? "border-[#101B2D] ring-2 ring-[#36C5F0]/50 shadow-sm"
          : "border-[#E2E8F0] hover:border-[#94A3B8]"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span
            className="h-3.5 w-3.5 rounded-full shrink-0"
            style={{ backgroundColor: getRouteColor(index) }}
            aria-hidden="true"
          />
          <h3 className="font-display text-base font-extrabold text-[#101B2D]">
            {route.route_name}
          </h3>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {route.restrictions ? (
            <StatusBadge
              label={`Restrictions: ${route.restrictions.status}`}
              tone={
                route.restrictions.status === "VIOLATION"
                  ? "danger"
                  : route.restrictions.status === "WARNING"
                    ? "warning"
                    : route.restrictions.status === "COMPATIBLE"
                      ? "success"
                      : "neutral"
              }
            />
          ) : null}
          {route.badges.map((badge) => (
            <StatusBadge
              key={badge}
              label={badge}
              tone={
                badge === "Preliminary Pick"
                  ? "info"
                  : badge === "Fastest"
                    ? "success"
                    : "navy"
              }
            />
          ))}
        </div>
      </div>

      <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
        <div>
          <p className="text-[11px] font-medium text-[#64748B]">Distance</p>
          <p className="font-display text-sm font-bold text-[#101B2D]">
            {route.distance_km} km
          </p>
        </div>
        <div>
          <p className="text-[11px] font-medium text-[#64748B]">Duration</p>
          <p className="font-display text-sm font-bold text-[#101B2D]">
            {route.duration_formatted}
          </p>
        </div>
        <div>
          <p className="text-[11px] font-medium text-[#64748B]">ETA</p>
          <p className="font-display text-sm font-bold text-[#101B2D]">
            {etaFormatted}
          </p>
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center gap-3 text-[11px] text-[#475569]">
        <span className="inline-flex items-center gap-1">
          <Compass className="h-3 w-3 text-[#0E6E91]" aria-hidden="true" />
          {deltaDistText}
        </span>
        <span className="inline-flex items-center gap-1">
          <Clock className="h-3 w-3 text-[#0E6E91]" aria-hidden="true" />
          {deltaDurText}
        </span>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[#F1F5F9] pt-3">
        <Button
          variant="ghost"
          size="sm"
          onClick={onToggleExpand}
          aria-expanded={isExpanded}
          rightIcon={
            isExpanded ? (
              <ChevronUp className="h-3.5 w-3.5" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5" />
            )
          }
        >
          {isExpanded ? "Hide Details" : "View Details"}
        </Button>

        <Button
          variant={isSelected ? "primary" : "outline"}
          size="sm"
          onClick={onSelect}
          leftIcon={
            isSelected ? <CheckCircle2 className="h-3.5 w-3.5 text-[#36C5F0]" /> : undefined
          }
        >
          {isSelected ? "Selected" : "Select Route"}
        </Button>
      </div>

      {isExpanded ? <RouteDetails route={route} /> : null}
    </article>
  );
}
