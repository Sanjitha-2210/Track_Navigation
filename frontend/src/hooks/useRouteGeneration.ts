import { useCallback, useEffect, useState } from "react";
import { generateRoutes, selectRoute } from "../services/routeService";
import type { ApiClientError } from "../types/api";
import type { ValidatedJourney } from "../types/journey";
import type {
  RouteComparisonSummary,
  RouteOption,
  RouteSelectResponse,
} from "../types/route";

export function useRouteGeneration(journey: ValidatedJourney | null) {
  const [routes, setRoutes] = useState<RouteOption[]>([]);
  const [comparison, setComparison] = useState<RouteComparisonSummary | null>(
    null
  );
  const [alternativesNotice, setAlternativesNotice] = useState<string | null>(
    null
  );
  const [truckNotice, setTruckNotice] = useState<string>(
    "Routes are based on standard road-routing data. Truck-specific road restrictions have not yet been verified."
  );
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [expandedRouteId, setExpandedRouteId] = useState<string | null>(null);

  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<ApiClientError | null>(null);

  const [isConfirming, setIsConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [confirmedSelection, setConfirmedSelection] =
    useState<RouteSelectResponse | null>(null);

  const runGeneration = useCallback(async () => {
    if (!journey) return;

    setIsLoading(true);
    setError(null);
    setConfirmedSelection(null);
    setConfirmError(null);

    try {
      const data = await generateRoutes(journey);
      setRoutes(data.routes);
      setComparison(data.comparison);
      setAlternativesNotice(data.alternatives_notice);
      if (data.truck_notice) {
        setTruckNotice(data.truck_notice);
      }
      const defaultId =
        data.comparison?.preliminary_recommended_route_id ??
        data.routes[0]?.route_id ??
        null;
      setSelectedRouteId(defaultId);
    } catch (err) {
      setRoutes([]);
      setComparison(null);
      setSelectedRouteId(null);
      setError(err as ApiClientError);
    } finally {
      setIsLoading(false);
    }
  }, [journey]);

  useEffect(() => {
    void runGeneration();
  }, [runGeneration]);

  const confirmSelectedRoute = useCallback(async () => {
    if (!journey || !selectedRouteId) return null;

    setIsConfirming(true);
    setConfirmError(null);

    try {
      const response = await selectRoute(journey.journey_id, selectedRouteId);
      setConfirmedSelection(response);
      return response;
    } catch (err) {
      const clientErr = err as ApiClientError;
      setConfirmError(clientErr.message);
      return null;
    } finally {
      setIsConfirming(false);
    }
  }, [journey, selectedRouteId]);

  const selectedRoute =
    routes.find((r) => r.route_id === selectedRouteId) ?? null;

  return {
    routes,
    comparison,
    alternativesNotice,
    truckNotice,
    selectedRouteId,
    setSelectedRouteId,
    selectedRoute,
    expandedRouteId,
    setExpandedRouteId,
    isLoading,
    error,
    isConfirming,
    confirmError,
    confirmedSelection,
    retry: runGeneration,
    confirmSelectedRoute,
  };
}
