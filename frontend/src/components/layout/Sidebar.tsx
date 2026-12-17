import { useEffect, useRef } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  CloudSun,
  Compass,
  LayoutDashboard,
  MapPin,
  Settings,
  ShieldAlert,
  Truck,
  X,
} from "lucide-react";
import { NAV_ITEMS } from "../../utils/sampleData";
import type { NavItemId } from "../../types/dashboard";

const NAV_ICONS: Record<NavItemId, typeof LayoutDashboard> = {
  overview: LayoutDashboard,
  "truck-profiles": Truck,
  "plan-journey": MapPin,
  "route-analysis": Compass,
  "weather-intelligence": CloudSun,
  "risk-analytics": ShieldAlert,
  settings: Settings,
};

export interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col bg-[#101B2D] text-white">
      {/* Brand header */}
      <div className="flex items-center gap-3 border-b border-white/10 px-5 py-5">
        <div
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#36C5F0]/15 text-[#36C5F0] ring-1 ring-[#36C5F0]/30"
          aria-hidden="true"
        >
          <Truck className="h-5 w-5" />
        </div>
        <div className="min-w-0">
          <p className="font-display text-base font-bold tracking-tight text-white">
            RouteWise AI
          </p>
          <p className="truncate text-[11px] font-medium text-[#94A3B8]">
            Weather-Aware Truck Routing
          </p>
        </div>
      </div>

      {/* Navigation */}
      <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-3 py-4">
        <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
          Operations
        </p>
        <ul className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = NAV_ICONS[item.id];
            return (
              <li key={item.id}>
                <NavLink
                  to={item.path}
                  end={item.path === "/"}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    `group flex min-h-[44px] items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                      isActive
                        ? "bg-[#263B53] text-white shadow-xs ring-1 ring-white/10"
                        : "text-[#CBD5E1] hover:bg-white/5 hover:text-white"
                    }`
                  }
                >
                  {({ isActive }) => (
                    <>
                      <span className="flex items-center gap-2.5 min-w-0">
                        <Icon
                          className={`h-4 w-4 shrink-0 ${
                            isActive
                              ? "text-[#36C5F0]"
                              : "text-[#94A3B8] group-hover:text-[#36C5F0]"
                          }`}
                          aria-hidden="true"
                        />
                        <span className="truncate">{item.label}</span>
                      </span>
                      {item.comingSoon ? (
                        <span className="shrink-0 rounded-full border border-[#36C5F0]/30 bg-[#36C5F0]/10 px-2 py-0.5 text-[10px] font-semibold text-[#36C5F0]">
                          Soon
                        </span>
                      ) : null}
                    </>
                  )}
                </NavLink>
              </li>
            );
          })}
        </ul>
      </nav>

      {/* Module footer */}
      <div className="border-t border-white/10 p-4">
        <div className="rounded-lg bg-[#182740] p-3 ring-1 ring-white/10">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#36C5F0]">
            <Activity className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Module 01 Active</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-[#94A3B8]">
            Foundation &amp; UI shell. Routing &amp; weather engines arrive in Modules 02–04.
          </p>
        </div>
      </div>
    </div>
  );
}

export function Sidebar({ mobileOpen, onCloseMobile }: SidebarProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (mobileOpen && !dialog.open) {
      dialog.showModal();
    } else if (!mobileOpen && dialog.open) {
      dialog.close();
    }
  }, [mobileOpen]);

  return (
    <>
      {/* Desktop persistent sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:w-64 lg:flex-col">
        <SidebarContent />
      </aside>

      {/* Mobile accessible modal drawer using native <dialog> */}
      <dialog
        ref={dialogRef}
        id="mobile-nav-drawer"
        aria-label="Mobile navigation drawer"
        onClose={onCloseMobile}
        onClick={(event) => {
          if (event.target === dialogRef.current) {
            onCloseMobile();
          }
        }}
        className="m-0 h-dvh max-h-none w-72 max-w-[85vw] border-0 bg-transparent p-0 backdrop:bg-[#101B2D]/60 backdrop:backdrop-blur-[1px] lg:hidden"
      >
        <div className="relative h-full w-full shadow-2xl">
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="absolute right-3 top-4 z-10 flex h-9 w-9 items-center justify-center rounded-lg text-[#CBD5E1] hover:bg-white/10 hover:text-white cursor-pointer"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
          <SidebarContent onNavigate={onCloseMobile} />
        </div>
      </dialog>
    </>
  );
}
