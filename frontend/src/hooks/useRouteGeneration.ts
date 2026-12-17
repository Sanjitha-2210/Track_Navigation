import { useCallback, useEffect, useRef, useState } from "react";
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
    "Evaluating truck-aware routing and road restrictions..."
  );
  const [routingProvider, setRoutingProvider] = useState<string | null>(null);
  const [routingMode, setRoutingMode] = useState<string | null>(null);
  const [verificationStatus, setVerificationStatus] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [expandedRouteId, setExpandedRouteId] = useState<string | null>(null);

  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<ApiClientError | null>(null);

  const [isConfirming, setIsConfirming] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [confirmedSelection, setConfirmedSelection] =
    useState<RouteSelectResponse | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const requestSeqRef = useRef(0);
  const inFlightJourneyIdRef = useRef<string | null>(null);

  const runGeneration = useCallback(
    async (force = false) => {
      if (!journey) return;
      if (!force && inFlightJourneyIdRef.current === journey.journey_id) {
        return;
      }

      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      const controller = new AbortController();
      abortControllerRef.current = controller;
      const seq = ++requestSeqRef.current;
      inFlightJourneyIdRef.current = journey.journey_id;

      // Clear stale results immediately so old routes are never shown as new
      setRoutes([]);
      setComparison(null);
      setSelectedRouteId(null);
      setWarnings([]);
      setIsLoading(true);
      setError(null);
      setConfirmedSelection(null);
      setConfirmError(null);

      try {
        const data = await generateRoutes(journey, {
          signal: controller.signal,
        });
        if (seq !== requestSeqRef.current || controller.signal.aborted) {
          return;
        }
        const validRoutes = Array.isArray(data.routes)
          ? data.routes.filter(
              (r) =>
                r &&
                typeof r.route_id === "string" &&
                r.geometry?.type === "LineString" &&
                Array.isArray(r.geometry.coordinates) &&
                r.geometry.coordinates.length >= 2
            )
          : [];

        if (validRoutes.length === 0 && data.routes.length > 0) {
          setError({
            kind: "server",
            message: "Routing engine returned incomplete route geometry.",
          });
          return;
        }

        setRoutes(validRoutes);
        setComparison(data.comparison);
        setAlternativesNotice(data.alternatives_notice);
        setRoutingProvider(data.routing_provider ?? validRoutes[0]?.provider ?? null);
        setRoutingMode(data.routing_mode ?? validRoutes[0]?.routing_mode ?? null);
        setVerificationStatus(data.restriction_verification_status ?? null);
        setWarnings(Array.isArray(data.warnings) ? data.warnings : []);
        if (data.truck_notice) {
          setTruckNotice(data.truck_notice);
        }
        const defaultId =
          data.recommended_route_id ??
          data.comparison?.preliminary_recommended_route_id ??
          validRoutes[0]?.route_id ??
          null;
        setSelectedRouteId(defaultId);
      } catch (err) {
        if (seq !== requestSeqRef.current) {
          return;
        }
        const clientErr = err as ApiClientError;
        if (clientErr.kind === "cancelled") {
          return;
        }
        setRoutes([]);
        setComparison(null);
        setSelectedRouteId(null);
        setError(clientErr);
      } finally {
        if (inFlightJourneyIdRef.current === journey.journey_id) {
          inFlightJourneyIdRef.current = null;
        }
        if (seq === requestSeqRef.current) {
          setIsLoading(false);
        }
      }
    },
    [journey]
  );

  useEffect(() => {
    void runGeneration(false);
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      inFlightJourneyIdRef.current = null;
    };
  }, [runGeneration]);

  const confirmSelectedRoute = useCallback(async () => {
    if (!journey || !selectedRouteId || isConfirming) return null;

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
  }, [journey, selectedRouteId, isConfirming]);

  const selectedRoute =
    routes.find((r) => r.route_id === selectedRouteId) ?? null;

  return {
    routes,
    comparison,
    alternativesNotice,
    truckNotice,
    routingProvider,
    routingMode,
    verificationStatus,
    warnings,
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
    retry: () => runGeneration(true),
    confirmSelectedRoute,
  };
}
