import { ArrowLeft, CheckCircle2, Clock } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { Button, Card, EmptyState, StatusBadge } from "../components/common";
import type { NavItem } from "../types/dashboard";
import type { ValidatedJourney } from "../types/journey";

export interface ComingSoonPageProps {
  item: NavItem;
}

export function ComingSoonPage({ item }: ComingSoonPageProps) {
  const navigate = useNavigate();
  const location = useLocation();
  const state = location.state as { validatedJourney?: ValidatedJourney } | null;
  const validatedJourney = state?.validatedJourney;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#101B2D]">
              {item.label}
            </h1>
            <StatusBadge
              label={`Coming Soon · ${item.moduleTag ?? "Upcoming"}`}
              tone="info"
            />
          </div>
          <p className="mt-1 text-sm text-[#475569]">{item.description}</p>
        </div>

        <Button
          variant="outline"
          size="md"
          onClick={() => navigate("/")}
          leftIcon={<ArrowLeft className="h-4 w-4" />}
        >
          Back to Overview
        </Button>
      </div>

      {validatedJourney ? (
        <Card padding="lg" className="border-[#16A36A]/35 space-y-3">
          <div className="flex items-center gap-2 text-sm font-bold text-[#117A4F]">
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            <span>Validated Journey Received from Module 02</span>
          </div>
          <p className="text-xs text-[#475569]">
            Journey Reference:{" "}
            <span className="font-mono font-semibold text-[#101B2D]">
              {validatedJourney.journey_id}
            </span>{" "}
            · {validatedJourney.origin.name} →{" "}
            {validatedJourney.destination.name} ·{" "}
            {validatedJourney.load_weight_lb.toLocaleString("en-US")} lb
          </p>
        </Card>
      ) : null}

      <Card padding="lg">
        <EmptyState
          icon={<Clock className="h-6 w-6 text-[#0E6E91]" />}
          title={`${item.label} is Scheduled for ${item.moduleTag ?? "a Future Module"}`}
          description="Module 02 completes journey configuration, HERE geocoding, and authoritative validation. Three-route generation and weather checkpoint analysis will be implemented in Module 03."
          action={
            <div className="flex flex-wrap justify-center gap-3">
              <Button variant="primary" size="md" onClick={() => navigate("/plan-journey")}>
                Plan Another Journey
              </Button>
              <Button variant="outline" size="md" onClick={() => navigate("/")}>
                Return to Overview
              </Button>
            </div>
          }
        />
      </Card>
    </div>
  );
}
