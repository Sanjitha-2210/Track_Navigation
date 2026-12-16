import { Bell, Menu, RefreshCw, User } from "lucide-react";
import type { BackendConnectionState, HealthResponse } from "../../types/api";
import { StatusBadge } from "../common/StatusBadge";

export interface TopbarProps {
  pageTitle: string;
  breadcrumb: string;
  connectionState: BackendConnectionState;
  health: HealthResponse | null;
  onRecheckHealth: () => void;
  mobileMenuOpen: boolean;
  onOpenMobileMenu: () => void;
}

export function Topbar({
  pageTitle,
  breadcrumb,
  connectionState,
  health,
  onRecheckHealth,
  mobileMenuOpen,
  onOpenMobileMenu,
}: TopbarProps) {
  const statusConfig = {
    checking: {
      label: "Checking API...",
      tone: "info" as const,
    },
    connected: {
      label: health ? `API Connected (v${health.version})` : "API Connected",
      tone: "success" as const,
    },
    unavailable: {
      label: "API Unavailable",
      tone: "danger" as const,
    },
  }[connectionState];

  return (
    <header className="sticky top-0 z-20 border-b border-[#E2E8F0] bg-white/95 backdrop-blur-xs">
      <div className="flex min-h-[64px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        {/* Left: mobile menu trigger + breadcrumb/title */}
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            aria-expanded={mobileMenuOpen}
            aria-controls="mobile-nav-drawer"
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[#CBD5E1] text-[#101B2D] hover:bg-[#F4F7FB] lg:hidden cursor-pointer"
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </button>

          <div className="min-w-0">
            <p className="truncate text-[11px] font-medium text-[#64748B]">
              RouteWise AI / {breadcrumb}
            </p>
            <p className="truncate font-display text-base font-bold text-[#101B2D] sm:text-lg">
              {pageTitle}
            </p>
          </div>
        </div>

        {/* Right: backend health indicator, notifications, user profile */}
        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          <div
            role="status"
            aria-live="polite"
            className="flex items-center gap-1.5"
          >
            <StatusBadge
              label={statusConfig.label}
              tone={statusConfig.tone}
              dot
            />
            <button
              type="button"
              onClick={onRecheckHealth}
              disabled={connectionState === "checking"}
              aria-label="Re-check backend API connection"
              title="Re-check backend API connection"
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#E2E8F0] text-[#475569] hover:bg-[#F4F7FB] hover:text-[#101B2D] disabled:opacity-50 cursor-pointer"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${
                  connectionState === "checking" ? "animate-spin" : ""
                }`}
                aria-hidden="true"
              />
            </button>
          </div>

          <button
            type="button"
            aria-label="Notifications (Module 01 placeholder)"
            className="relative hidden h-9 w-9 items-center justify-center rounded-lg border border-[#E2E8F0] text-[#475569] hover:bg-[#F4F7FB] hover:text-[#101B2D] sm:flex cursor-pointer"
          >
            <Bell className="h-4 w-4" aria-hidden="true" />
            <span
              className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-[#36C5F0]"
              aria-hidden="true"
            />
          </button>

          <div className="hidden items-center gap-2.5 border-l border-[#E2E8F0] pl-3 md:flex">
            <div
              className="flex h-9 w-9 items-center justify-center rounded-full bg-[#101B2D] text-white"
              aria-hidden="true"
            >
              <User className="h-4 w-4" />
            </div>
            <div className="leading-tight">
              <p className="text-xs font-semibold text-[#101B2D]">
                Dispatch Ops
              </p>
              <p className="text-[11px] text-[#64748B]">Fleet Coordinator</p>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}
