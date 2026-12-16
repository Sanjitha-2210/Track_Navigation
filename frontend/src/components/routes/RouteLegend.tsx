import type { RouteOption } from "../../types/route";

export const ROUTE_COLORS = ["#0284C7", "#16A36A", "#D97706"] as const;

export function getRouteColor(index: number): string {
  return ROUTE_COLORS[index % ROUTE_COLORS.length];
}

export interface RouteLegendProps {
  routes: RouteOption[];
  selectedRouteId: string | null;
}

export function RouteLegend({ routes, selectedRouteId }: RouteLegendProps) {
  return (
    <div className="flex flex-wrap items-center gap-4 text-xs text-[#475569]">
      {routes.map((route, idx) => {
        const isSelected = route.route_id === selectedRouteId;
        return (
          <span
            key={route.route_id}
            className={`inline-flex items-center gap-2 rounded-full px-2.5 py-1 ${
              isSelected
                ? "bg-[#101B2D] font-semibold text-white"
                : "bg-[#F1F5F9] text-[#263B53]"
            }`}
          >
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: getRouteColor(idx) }}
              aria-hidden="true"
            />
            <span>{route.route_name}</span>
            <span>({route.distance_km} km)</span>
          </span>
        );
      })}
    </div>
  );
}
