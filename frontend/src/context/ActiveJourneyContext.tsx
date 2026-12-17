import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { fetchSavedJourney } from "../services/journeyService";
import type { ValidatedJourney } from "../types/journey";
import type { RouteOption } from "../types/route";
import type { WeatherAnalyzeResponse } from "../types/weather";

const ACTIVE_JOURNEY_STORAGE_KEY = "routewise:active_journey_id";

export interface ActiveJourneyContextValue {
  activeJourney: ValidatedJourney | null;
  activeRoutes: RouteOption[];
  selectedRoute: RouteOption | null;
  weatherAnalysis: WeatherAnalyzeResponse | null;
  setActiveJourney: (journey: ValidatedJourney | null) => void;
  setActiveRoutes: (routes: RouteOption[]) => void;
  setSelectedRoute: (route: RouteOption | null) => void;
  setWeatherAnalysis: (analysis: WeatherAnalyzeResponse | null) => void;
}

const ActiveJourneyContext = createContext<ActiveJourneyContextValue | null>(null);

const NOOP_CONTEXT: ActiveJourneyContextValue = {
  activeJourney: null,
  activeRoutes: [],
  selectedRoute: null,
  weatherAnalysis: null,
  setActiveJourney: () => {},
  setActiveRoutes: () => {},
  setSelectedRoute: () => {},
  setWeatherAnalysis: () => {},
};

export function ActiveJourneyProvider({ children }: { children: ReactNode }) {
  const [activeJourney, setActiveJourneyState] = useState<ValidatedJourney | null>(null);
  const [activeRoutes, setActiveRoutes] = useState<RouteOption[]>([]);
  const [selectedRoute, setSelectedRoute] = useState<RouteOption | null>(null);
  const [weatherAnalysis, setWeatherAnalysis] = useState<WeatherAnalyzeResponse | null>(
    null
  );

  const setActiveJourney = useCallback((journey: ValidatedJourney | null) => {
    setActiveJourneyState((prev) => {
      if (prev?.journey_id !== journey?.journey_id) {
        setActiveRoutes([]);
        setSelectedRoute(null);
        setWeatherAnalysis(null);
      }
      return journey;
    });
    try {
      if (journey?.journey_id) {
        sessionStorage.setItem(ACTIVE_JOURNEY_STORAGE_KEY, journey.journey_id);
      } else {
        sessionStorage.removeItem(ACTIVE_JOURNEY_STORAGE_KEY);
      }
    } catch {
      // Ignore storage errors in restricted environments
    }
  }, []);

  // Hydrate active journey and routes from SQLite after a browser refresh
  useEffect(() => {
    let savedId: string | null = null;
    try {
      savedId = sessionStorage.getItem(ACTIVE_JOURNEY_STORAGE_KEY);
    } catch {
      savedId = null;
    }
    if (!savedId || activeJourney) return;

    let cancelled = false;
    void fetchSavedJourney(savedId)
      .then((res) => {
        if (cancelled || !res.journey) return;
        setActiveJourneyState(res.journey);
        if (Array.isArray(res.routes) && res.routes.length > 0) {
          setActiveRoutes(res.routes);
          const selId = res.journey.selected_route_id;
          if (selId) {
            const match = res.routes.find((r) => r.route_id === selId) ?? null;
            setSelectedRoute(match);
          }
        }
      })
      .catch(() => {
        // Ignore if backend unavailable or journey not found
      });

    return () => {
      cancelled = true;
    };
  }, [activeJourney]);

  return (
    <ActiveJourneyContext.Provider
      value={{
        activeJourney,
        activeRoutes,
        selectedRoute,
        weatherAnalysis,
        setActiveJourney,
        setActiveRoutes,
        setSelectedRoute,
        setWeatherAnalysis,
      }}
    >
      {children}
    </ActiveJourneyContext.Provider>
  );
}

export function useActiveJourney(): ActiveJourneyContextValue {
  return useContext(ActiveJourneyContext) ?? NOOP_CONTEXT;
}
