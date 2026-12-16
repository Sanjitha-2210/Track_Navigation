import { useCallback, useEffect, useState } from "react";
import { fetchBackendHealth } from "../services/healthService";
import type {
  ApiClientError,
  BackendConnectionState,
  HealthResponse,
} from "../types/api";

export interface UseBackendHealthResult {
  connectionState: BackendConnectionState;
  health: HealthResponse | null;
  error: ApiClientError | null;
  lastCheckedAt: Date | null;
  recheck: () => Promise<void>;
}

export function useBackendHealth(): UseBackendHealthResult {
  const [connectionState, setConnectionState] =
    useState<BackendConnectionState>("checking");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<ApiClientError | null>(null);
  const [lastCheckedAt, setLastCheckedAt] = useState<Date | null>(null);

  const recheck = useCallback(async () => {
    setConnectionState("checking");
    setError(null);

    try {
      const data = await fetchBackendHealth();
      if (data.status === "healthy") {
        setHealth(data);
        setConnectionState("connected");
      } else {
        setHealth(data);
        setConnectionState("unavailable");
        setError({
          kind: "server",
          message: `Unexpected health status: ${data.status}`,
        });
      }
    } catch (err) {
      setHealth(null);
      setConnectionState("unavailable");
      setError(err as ApiClientError);
    } finally {
      setLastCheckedAt(new Date());
    }
  }, []);

  useEffect(() => {
    void recheck();
  }, [recheck]);

  return {
    connectionState,
    health,
    error,
    lastCheckedAt,
    recheck,
  };
}
