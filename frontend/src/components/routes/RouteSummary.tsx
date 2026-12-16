import { CalendarClock, MapPin, Navigation, Weight } from "lucide-react";
import { useNavigate } from "react-router-dom";
import type { ValidatedJourney } from "../../types/journey";
import { Button } from "../common/Button";
import { Card } from "../common/Card";

export interface RouteSummaryProps {
  journey: ValidatedJourney;
}

export function RouteSummary({ journey }: RouteSummaryProps) {
  const navigate = useNavigate();

  return (
    <Card padding="md">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-xs">
          <div className="flex items-center gap-1.5 text-[#101B2D]">
            <MapPin className="h-4 w-4 text-[#16A36A]" aria-hidden="true" />
            <span className="font-semibold">{journey.origin.name}</span>
            <span className="text-[#64748B]">→</span>
            <Navigation className="h-4 w-4 text-[#E24B4B]" aria-hidden="true" />
            <span className="font-semibold">{journey.destination.name}</span>
          </div>

          <div className="flex items-center gap-1.5 text-[#475569]">
            <CalendarClock className="h-4 w-4 text-[#0E6E91]" aria-hidden="true" />
            <span>
              {journey.departure_datetime} ({journey.departure_timezone})
            </span>
          </div>

          <div className="flex items-center gap-1.5 text-[#475569]">
            <Weight className="h-4 w-4 text-[#263B53]" aria-hidden="true" />
            <span>{journey.load_weight_lb.toLocaleString("en-US")} lb</span>
          </div>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => navigate("/plan-journey")}
        >
          Modify Journey
        </Button>
      </div>
    </Card>
  );
}
