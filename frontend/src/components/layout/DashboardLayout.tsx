import { useState, type ReactNode } from "react";
import type { BackendConnectionState, HealthResponse } from "../../types/api";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

export interface DashboardLayoutProps {
  pageTitle: string;
  breadcrumb: string;
  connectionState: BackendConnectionState;
  health: HealthResponse | null;
  onRecheckHealth: () => void;
  children: ReactNode;
}

export function DashboardLayout({
  pageTitle,
  breadcrumb,
  connectionState,
  health,
  onRecheckHealth,
  children,
}: DashboardLayoutProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-[#F4F7FB] text-[#101B2D] overflow-x-hidden">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <Sidebar
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="flex min-h-screen flex-col lg:pl-64">
        <Topbar
          pageTitle={pageTitle}
          breadcrumb={breadcrumb}
          connectionState={connectionState}
          health={health}
          onRecheckHealth={onRecheckHealth}
          mobileMenuOpen={mobileMenuOpen}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
        />

        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 px-4 py-6 sm:px-6 lg:px-8 focus:outline-none"
        >
          <div className="mx-auto max-w-7xl space-y-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
