import { CloudSun, Compass, MapPin, ShieldAlert } from "lucide-react";

const STEPS = [
  {
    number: 1,
    label: "Journey Details",
    status: "current" as const,
    icon: MapPin,
  },
  {
    number: 2,
    label: "Route Options",
    status: "upcoming" as const,
    icon: Compass,
  },
  {
    number: 3,
    label: "Weather Analysis",
    status: "upcoming" as const,
    icon: CloudSun,
  },
  {
    number: 4,
    label: "Risk Assessment",
    status: "upcoming" as const,
    icon: ShieldAlert,
  },
];

export function JourneyProgress() {
  return (
    <nav
      aria-label="Journey workflow steps"
      className="rounded-xl border border-[#E2E8F0] bg-white p-4 shadow-[0_1px_2px_rgba(16,27,45,0.04)]"
    >
      <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {STEPS.map((step) => {
          const Icon = step.icon;
          const isCurrent = step.status === "current";
          return (
            <li
              key={step.number}
              aria-current={isCurrent ? "step" : undefined}
              className={`flex items-center gap-3 rounded-lg border px-3.5 py-2.5 transition-colors ${
                isCurrent
                  ? "border-[#36C5F0] bg-[#36C5F0]/8 text-[#101B2D]"
                  : "border-[#E2E8F0] bg-[#F8FAFC] text-[#64748B]"
              }`}
            >
              <div
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs font-bold ${
                  isCurrent
                    ? "bg-[#101B2D] text-[#36C5F0]"
                    : "bg-[#E2E8F0] text-[#475569]"
                }`}
                aria-hidden="true"
              >
                <Icon className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="text-[11px] font-semibold uppercase tracking-wider">
                  Step {step.number}{" "}
                  {isCurrent ? "· Active" : "· Upcoming"}
                </p>
                <p
                  className={`truncate text-sm font-bold ${
                    isCurrent ? "text-[#101B2D]" : "text-[#475569]"
                  }`}
                >
                  {step.label}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
