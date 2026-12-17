import { ArrowRight, CloudSun, Compass, MapPin, ShieldAlert } from "lucide-react";

const STEPS = [
  {
    number: 1,
    label: "Journey Details",
    active: true,
    icon: MapPin,
  },
  {
    number: 2,
    label: "Route Options",
    active: false,
    icon: Compass,
  },
  {
    number: 3,
    label: "Weather Analysis",
    active: false,
    icon: CloudSun,
  },
  {
    number: 4,
    label: "Risk Assessment",
    active: false,
    icon: ShieldAlert,
  },
];

export function JourneyProgress() {
  return (
    <nav aria-label="Journey workflow steps" className="flex flex-wrap items-center gap-1.5">
      <ol className="flex flex-wrap items-center gap-1.5">
        {STEPS.map((step, index) => {
          const Icon = step.icon;
          return (
            <li key={step.number} className="flex items-center gap-1.5">
              <div
                aria-current={step.active ? "step" : undefined}
                className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                  step.active
                    ? "border-[#36C5F0] bg-[#36C5F0]/10 text-[#101B2D]"
                    : "border-[#E2E8F0] bg-white text-[#475569]"
                }`}
              >
                <span
                  className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md ${
                    step.active
                      ? "bg-[#101B2D] text-[#36C5F0]"
                      : "bg-[#E2E8F0] text-[#475569]"
                  }`}
                  aria-hidden="true"
                >
                  <Icon className="h-3 w-3" />
                </span>
                <span className="whitespace-nowrap">
                  {step.number}. {step.label}
                </span>
              </div>
              {index < STEPS.length - 1 ? (
                <ArrowRight
                  className="h-3.5 w-3.5 shrink-0 text-[#64748B]"
                  aria-hidden="true"
                />
              ) : null}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
