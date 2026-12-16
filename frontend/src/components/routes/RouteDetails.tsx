import type { RouteOption } from "../../types/route";

export interface RouteDetailsProps {
  route: RouteOption;
}

export function RouteDetails({ route }: RouteDetailsProps) {
  const etaFormatted = new Date(route.estimated_arrival_datetime).toLocaleString(
    undefined,
    {
      dateStyle: "medium",
      timeStyle: "short",
    }
  );

  return (
    <div className="mt-3 space-y-3 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        <div>
          <p className="text-[11px] font-semibold text-[#64748B]">Distance</p>
          <p className="font-bold text-[#101B2D]">{route.distance_km} km</p>
        </div>
        <div>
          <p className="text-[11px] font-semibold text-[#64748B]">Duration</p>
          <p className="font-bold text-[#101B2D]">{route.duration_formatted}</p>
        </div>
        <div className="col-span-2 sm:col-span-1">
          <p className="text-[11px] font-semibold text-[#64748B]">Estimated Arrival</p>
          <p className="font-bold text-[#101B2D]">{etaFormatted}</p>
        </div>
      </div>

      {route.summary ? (
        <div>
          <p className="text-[11px] font-semibold text-[#64748B]">Corridor Summary</p>
          <p className="mt-0.5 font-medium text-[#263B53]">{route.summary}</p>
        </div>
      ) : null}

      {route.steps.length > 0 ? (
        <div>
          <p className="mb-1.5 text-[11px] font-semibold text-[#64748B]">
            Navigation Steps ({route.steps.length} total)
          </p>
          <ol className="max-h-44 space-y-1.5 overflow-y-auto pr-1">
            {route.steps.slice(0, 20).map((step, idx) => (
              <li
                key={`${route.route_id}-step-${idx}`}
                className="flex items-center justify-between gap-2 rounded border border-[#E2E8F0] bg-white px-2.5 py-1.5"
              >
                <span className="truncate text-[#101B2D]">
                  <span className="font-semibold text-[#64748B]">
                    {idx + 1}.
                  </span>{" "}
                  {[step.maneuver_type, step.maneuver_modifier]
                    .filter(Boolean)
                    .join(" ")}{" "}
                  {step.road_name ? `onto ${step.road_name}` : ""}
                </span>
                <span className="shrink-0 font-mono text-[11px] text-[#475569]">
                  {(step.distance_meters / 1000).toFixed(1)} km
                </span>
              </li>
            ))}
          </ol>
        </div>
      ) : null}
    </div>
  );
}
