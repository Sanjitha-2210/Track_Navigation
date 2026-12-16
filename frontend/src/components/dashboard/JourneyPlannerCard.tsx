import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { CalendarClock, Info, MapPin, Navigation, Weight } from "lucide-react";
import { Button } from "../common/Button";
import { Card } from "../common/Card";
import { Input } from "../common/Input";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge } from "../common/StatusBadge";

export function JourneyPlannerCard() {
  const navigate = useNavigate();
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [departure, setDeparture] = useState("2026-12-16T08:00");
  const [loadWeight, setLoadWeight] = useState("42000");
  const [previewNoticeVisible, setPreviewNoticeVisible] = useState(false);

  const handlePreviewSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPreviewNoticeVisible(true);
    navigate("/plan-journey");
  };

  return (
    <Card padding="lg">
      <SectionHeader
        title="Plan a Safe Journey"
        subtitle="Configure origin, destination, departure window, and truck load weight for weather-aware routing."
        badge={<StatusBadge label="Module 02 Active" tone="success" />}
        action={
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate("/plan-journey")}
          >
            Open Journey Planner
          </Button>
        }
      />

      <form
        onSubmit={handlePreviewSubmit}
        className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5 lg:items-end"
      >
        <Input
          label="Origin"
          name="origin"
          value={origin}
          onChange={(e) => setOrigin(e.target.value)}
          placeholder="e.g., Chicago, IL"
          leadingIcon={<MapPin className="h-4 w-4" />}
        />

        <Input
          label="Destination"
          name="destination"
          value={destination}
          onChange={(e) => setDestination(e.target.value)}
          placeholder="e.g., Denver, CO"
          leadingIcon={<Navigation className="h-4 w-4" />}
        />

        <Input
          label="Departure Date & Time"
          name="departure"
          type="datetime-local"
          value={departure}
          onChange={(e) => setDeparture(e.target.value)}
          leadingIcon={<CalendarClock className="h-4 w-4" />}
        />

        <Input
          label="Truck Load Weight (lbs)"
          name="loadWeight"
          type="text"
          inputMode="numeric"
          value={loadWeight}
          onChange={(e) => setLoadWeight(e.target.value)}
          placeholder="e.g., 42000"
          leadingIcon={<Weight className="h-4 w-4" />}
        />

        <Button
          type="submit"
          variant="secondary"
          size="md"
          className="w-full"
          rightIcon={<Navigation className="h-4 w-4" />}
        >
          Plan Safe Route
        </Button>
      </form>

      {previewNoticeVisible ? (
        <div
          role="status"
          aria-live="polite"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-[#36C5F0]/35 bg-[#36C5F0]/10 px-3.5 py-2.5 text-xs text-[#101B2D]"
        >
          <Info
            className="mt-0.5 h-4 w-4 shrink-0 text-[#0E6E91]"
            aria-hidden="true"
          />
          <p>
            <strong>Module 01 UI Preview:</strong> HERE Routing API v8 &amp;
            Open-Meteo checkpoint analysis will be wired in Module 02–03. No
            routes are generated in Module 01.
          </p>
        </div>
      ) : null}
    </Card>
  );
}
