import { ArrowRight, CheckCircle2, Info, Loader2 } from "lucide-react";
import { useNavigate } from "react-router-dom";
import type { RouteOption, RouteSelectResponse } from "../../types/route";
import { Button } from "../common/Button";
import { Card } from "../common/Card";
import { ErrorState } from "../common/ErrorState";
import { SectionHeader } from "../common/SectionHeader";
import { RouteOptionCard } from "./RouteOptionCard";

export interface RouteComparisonProps {
  routes: RouteOption[];
  alternativesNotice: string | null;
  selectedRouteId: string | null;
  expandedRouteId: string | null;
  isConfirming: boolean;
  confirmError: string | null;
  confirmedSelection: RouteSelectResponse | null;
  onSelectRoute: (routeId: string) => void;
  onToggleExpand: (routeId: string) => void;
  onConfirmRoute: () => void;
}

export function RouteComparison({
  routes,
  alternativesNotice,
  selectedRouteId,
  expandedRouteId,
  isConfirming,
  confirmError,
  confirmedSelection,
  onSelectRoute,
  onToggleExpand,
  onConfirmRoute,
}: RouteComparisonProps) {
  const navigate = useNavigate();

  return (
    <Card padding="lg" className="space-y-4">
      <SectionHeader
        title={`Route Options (${routes.length})`}
        subtitle="Preliminary comparison based on distance and travel time only."
      />

      {alternativesNotice ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-[#36C5F0]/35 bg-[#36C5F0]/10 px-3 py-2 text-xs text-[#101B2D]"
        >
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#0E6E91]" aria-hidden="true" />
          <p>{alternativesNotice}</p>
        </div>
      ) : null}

      <div className="space-y-3">
        {routes.map((route, idx) => (
          <RouteOptionCard
            key={route.route_id}
            route={route}
            index={idx}
            isSelected={route.route_id === selectedRouteId}
            isExpanded={route.route_id === expandedRouteId}
            onSelect={() => onSelectRoute(route.route_id)}
            onToggleExpand={() =>
              onToggleExpand(
                expandedRouteId === route.route_id ? "" : route.route_id
              )
            }
          />
        ))}
      </div>

      {confirmError ? (
        <ErrorState
          title="Route Selection Failed"
          message={confirmError}
          onRetry={onConfirmRoute}
        />
      ) : null}

      {confirmedSelection ? (
        <div className="space-y-3 rounded-xl border border-[#16A36A]/35 bg-[#16A36A]/8 p-4">
          <div className="flex items-start gap-2.5">
            <CheckCircle2
              className="mt-0.5 h-5 w-5 shrink-0 text-[#117A4F]"
              aria-hidden="true"
            />
            <div>
              <p className="text-sm font-bold text-[#101B2D]">
                {confirmedSelection.selected_route.route_name} Confirmed
              </p>
              <p className="mt-0.5 text-xs text-[#475569]">
                {confirmedSelection.message}
              </p>
            </div>
          </div>

          <Button
            variant="secondary"
            size="md"
            className="w-full"
            onClick={() =>
              navigate("/weather-intelligence", {
                state: {
                  validatedJourney: confirmedSelection.journey,
                  selectedRoute: confirmedSelection.selected_route,
                  routes,
                },
              })
            }
            rightIcon={<ArrowRight className="h-4 w-4" />}
          >
            Continue to Weather Intelligence (Module 04)
          </Button>
        </div>
      ) : (
        <Button
          variant="secondary"
          size="lg"
          className="w-full"
          disabled={!selectedRouteId || isConfirming}
          onClick={onConfirmRoute}
          leftIcon={
            isConfirming ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <CheckCircle2 className="h-4 w-4" />
            )
          }
        >
          {isConfirming ? "Confirming Route..." : "Confirm Selected Route"}
        </Button>
      )}
    </Card>
  );
}
