import { AlertTriangle, Compass } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
} from "../components/common";
import {
  RouteComparison,
  RouteMap,
  RouteSummary,
} from "../components/routes";
import { useRouteGeneration } from "../hooks/useRouteGeneration";
import type { ValidatedJourney } from "../types/journey";

export function RouteResultsPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const state = location.state as { validatedJourney?: ValidatedJourney } | null;
  const journey = state?.validatedJourney ?? null;

  const {
    routes,
    alternativesNotice,
    truckNotice,
    selectedRouteId,
    setSelectedRouteId,
    expandedRouteId,
    setExpandedRouteId,
    isLoading,
    error,
    isConfirming,
    confirmError,
    confirmedSelection,
    retry,
    confirmSelectedRoute,
  } = useRouteGeneration(journey);

  if (!journey) {
    return (
      <div className="space-y-6">
        <header className="space-y-1">
          <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#101B2D] sm:text-3xl">
            Route Analysis
          </h1>
          <p className="text-sm text-[#475569]">
            Generate and compare up to three real road routes from OSRM.
          </p>
        </header>

        <Card padding="lg">
          <EmptyState
            icon={<Compass className="h-6 w-6 text-[#0E6E91]" />}
            title="No Confirmed Journey Selected"
            description="Complete and validate your origin, destination, departure time, and load weight in Plan a Journey to generate alternative routes."
            action={
              <Button
                variant="secondary"
                size="md"
                onClick={() => navigate("/plan-journey")}
              >
                Go to Plan a Journey
              </Button>
            }
          />
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#101B2D] sm:text-3xl">
          Route Analysis &amp; Comparison
        </h1>
        <p className="text-sm text-[#475569]">
          Compare real OSRM route alternatives by distance, duration, and
          estimated arrival time.
        </p>
      </header>

      {/* Top Journey Summary */}
      <RouteSummary journey={journey} />

      {/* Mandatory Truck-Routing Limitation Notice */}
      <div
        role="note"
        className="flex items-start gap-2.5 rounded-xl border border-[#F2A93B]/45 bg-[#F2A93B]/10 px-4 py-3 text-xs text-[#101B2D]"
      >
        <AlertTriangle
          className="mt-0.5 h-4 w-4 shrink-0 text-[#9A610A]"
          aria-hidden="true"
        />
        <p>
          <strong>Standard Road-Routing Notice:</strong> {truckNotice}
        </p>
      </div>

      {isLoading ? (
        <div className="space-y-4">
          <LoadingState label="Generating alternative routes via OSRM..." />
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <div className="h-80 animate-pulse rounded-xl border border-[#E2E8F0] bg-white xl:col-span-2" />
            <div className="h-80 animate-pulse rounded-xl border border-[#E2E8F0] bg-white" />
          </div>
        </div>
      ) : error ? (
        <ErrorState
          title="Unable to Generate Routes"
          message={error.message}
          onRetry={() => {
            void retry();
          }}
        />
      ) : routes.length === 0 ? (
        <Card padding="lg">
          <EmptyState
            icon={<Compass className="h-6 w-6 text-[#0E6E91]" />}
            title="No Drivable Routes Found"
            description="The routing provider could not find a drivable road route between the selected coordinates."
            action={
              <Button
                variant="outline"
                size="md"
                onClick={() => navigate("/plan-journey")}
              >
                Adjust Locations
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <div className="xl:col-span-2">
            <RouteMap
              origin={journey.origin}
              destination={journey.destination}
              routes={routes}
              selectedRouteId={selectedRouteId}
            />
          </div>

          <div>
            <RouteComparison
              routes={routes}
              alternativesNotice={alternativesNotice}
              selectedRouteId={selectedRouteId}
              expandedRouteId={expandedRouteId}
              isConfirming={isConfirming}
              confirmError={confirmError}
              confirmedSelection={confirmedSelection}
              onSelectRoute={(id) => setSelectedRouteId(id)}
              onToggleExpand={(id) => setExpandedRouteId(id || null)}
              onConfirmRoute={() => {
                void confirmSelectedRoute();
              }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
