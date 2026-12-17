import { renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useRouteGeneration } from "../useRouteGeneration";
import * as routeService from "../../services/routeService";
import type { ValidatedJourney } from "../../types/journey";

const mockJourney: ValidatedJourney = {
  journey_id: "j-test-1",
  origin: {
    id: "coimbatore",
    name: "Coimbatore",
    address: "Coimbatore, TN",
    city: "Coimbatore",
    state: "Tamil Nadu",
    country: "India",
    latitude: 11.0168,
    longitude: 76.9558,
  },
  destination: {
    id: "chennai",
    name: "Chennai",
    address: "Chennai, TN",
    city: "Chennai",
    state: "Tamil Nadu",
    country: "India",
    latitude: 13.0827,
    longitude: 80.2707,
  },
  departure_datetime: "2026-12-20T09:00:00+05:30",
  departure_timezone: "Asia/Kolkata",
  load_weight_lb: 55000,
  validation_status: "valid",
};

describe("useRouteGeneration", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("terminates loading cleanly on error and clears stale routes", async () => {
    vi.spyOn(routeService, "generateRoutes").mockRejectedValue({
      kind: "timeout",
      message: "Routing engine timed out.",
    });

    const { result } = renderHook(() => useRouteGeneration(mockJourney));

    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.routes).toEqual([]);
    expect(result.current.error?.kind).toBe("timeout");
  });

  it("aborts in-flight request on unmount", async () => {
    let capturedSignal: AbortSignal | undefined;
    vi.spyOn(routeService, "generateRoutes").mockImplementation((_j, opts) => {
      capturedSignal = opts?.signal;
      return new Promise(() => {});
    });

    const { unmount } = renderHook(() => useRouteGeneration(mockJourney));
    await waitFor(() => expect(capturedSignal).toBeDefined());
    expect(capturedSignal?.aborted).toBe(false);
    unmount();
    expect(capturedSignal?.aborted).toBe(true);
  });

  it("tracks Valhalla truck routing metadata", async () => {
    vi.spyOn(routeService, "generateRoutes").mockResolvedValue({
      success: true,
      request_id: "req-1",
      status: "success",
      journey_id: "j-test-1",
      routing_provider: "valhalla",
      routing_mode: "truck",
      restriction_verification_status: "VERIFIED_COMPATIBLE",
      recommended_route_id: "j-test-1-route-a",
      warnings: [],
      routes: [
        {
          route_id: "j-test-1-route-a",
          route_name: "Route A",
          provider: "valhalla",
          routing_mode: "truck",
          distance_meters: 505000,
          distance_km: 505,
          duration_seconds: 28800,
          duration_minutes: 480,
          duration_formatted: "8h",
          estimated_arrival_datetime: "2026-12-20T17:00:00+05:30",
          summary: "NH 544 / NH 48",
          geometry: {
            type: "LineString",
            coordinates: [
              [76.9558, 11.0168],
              [80.2707, 13.0827],
            ],
          },
          steps: [],
          delta_distance_km: 0,
          delta_duration_minutes: 0,
          preliminary_score: 1.0,
          badges: ["Fastest", "Shortest"],
        },
      ],
      comparison: {
        shortest_route_id: "j-test-1-route-a",
        fastest_route_id: "j-test-1-route-a",
        preliminary_recommended_route_id: "j-test-1-route-a",
        scoring_method: "50/50",
      },
      alternatives_count: 1,
      alternatives_notice: null,
      truck_notice: "Truck-aware routing & OpenStreetMap restriction check completed.",
    });

    const { result } = renderHook(() => useRouteGeneration(mockJourney));
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    expect(result.current.routingProvider).toBe("valhalla");
    expect(result.current.routingMode).toBe("truck");
    expect(result.current.verificationStatus).toBe("VERIFIED_COMPATIBLE");
    expect(result.current.routes).toHaveLength(1);
  });
});
