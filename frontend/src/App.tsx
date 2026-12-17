import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { DashboardLayout } from "./components/layout";
import { ActiveJourneyProvider } from "./context/ActiveJourneyContext";
import { useBackendHealth } from "./hooks/useBackendHealth";
import { ComingSoonPage } from "./pages/ComingSoonPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PlanJourneyPage } from "./pages/PlanJourneyPage";
import { RiskAnalyticsPage } from "./pages/RiskAnalyticsPage";
import { RouteResultsPage } from "./pages/RouteResultsPage";
import { TruckProfilesPage } from "./pages/TruckProfilesPage";
import { WeatherIntelligencePage } from "./pages/WeatherIntelligencePage";
import { NAV_ITEMS } from "./utils/sampleData";

function AppShell() {
  const location = useLocation();
  const { connectionState, health, error, recheck } = useBackendHealth();

  const activeNav =
    NAV_ITEMS.find((item) => item.path === location.pathname) ?? NAV_ITEMS[0];

  return (
    <DashboardLayout
      pageTitle={activeNav.label}
      breadcrumb={activeNav.label}
      connectionState={connectionState}
      health={health}
      onRecheckHealth={() => {
        void recheck();
      }}
    >
      <Routes>
        <Route
          path="/"
          element={
            <OverviewPage
              connectionState={connectionState}
              error={error}
              onRecheckHealth={() => {
                void recheck();
              }}
            />
          }
        />
        <Route path="/truck-profiles" element={<TruckProfilesPage />} />
        <Route path="/plan-journey" element={<PlanJourneyPage />} />
        <Route path="/route-analysis" element={<RouteResultsPage />} />
        <Route path="/weather-intelligence" element={<WeatherIntelligencePage />} />
        <Route path="/risk-analytics" element={<RiskAnalyticsPage />} />
        {NAV_ITEMS.filter(
          (item) =>
            item.path !== "/" &&
            item.path !== "/truck-profiles" &&
            item.path !== "/plan-journey" &&
            item.path !== "/route-analysis" &&
            item.path !== "/weather-intelligence" &&
            item.path !== "/risk-analytics"
        ).map((item) => (
          <Route
            key={item.id}
            path={item.path}
            element={<ComingSoonPage item={item} />}
          />
        ))}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </DashboardLayout>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <ActiveJourneyProvider>
        <AppShell />
      </ActiveJourneyProvider>
    </BrowserRouter>
  );
}

export default App;
