import { Calendar, Clock, Globe } from "lucide-react";
import { getLocalTodayDateString } from "../../hooks/useJourneyForm";
import { Card } from "../common/Card";
import { Input } from "../common/Input";
import { SectionHeader } from "../common/SectionHeader";

export interface JourneyDateTimeProps {
  departureDate: string;
  departureTime: string;
  timezone: string;
  dateError?: string;
  timeError?: string;
  onDateChange: (value: string) => void;
  onTimeChange: (value: string) => void;
  embedded?: boolean;
}

export function JourneyDateTime({
  departureDate,
  departureTime,
  timezone,
  dateError,
  timeError,
  onDateChange,
  onTimeChange,
  embedded = false,
}: JourneyDateTimeProps) {
  const minDate = getLocalTodayDateString();

  const fields = (
    <div className="space-y-2">
      {embedded ? (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-semibold text-[#334155]">
            Departure Date &amp; Time *
          </span>
          <span className="inline-flex items-center gap-1 rounded-full border border-[#CBD5E1] bg-[#F8FAFC] px-2 py-0.5 text-[11px] font-medium text-[#263B53]">
            <Globe className="h-3 w-3 text-[#0E6E91]" aria-hidden="true" />
            {timezone}
          </span>
        </div>
      ) : (
        <SectionHeader
          title="Departure Scheduling"
          subtitle="Select a future departure date and time in your local timezone."
          badge={
            <span className="inline-flex items-center gap-1 rounded-full border border-[#CBD5E1] bg-[#F8FAFC] px-2.5 py-0.5 text-xs font-medium text-[#263B53]">
              <Globe className="h-3 w-3 text-[#0E6E91]" aria-hidden="true" />
              {timezone}
            </span>
          }
        />
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          label="Departure Date"
          name="departureDate"
          type="date"
          min={minDate}
          value={departureDate}
          onChange={(e) => onDateChange(e.target.value)}
          error={dateError}
          leadingIcon={<Calendar className="h-4 w-4" />}
          required
        />

        <Input
          label="Departure Time"
          name="departureTime"
          type="time"
          value={departureTime}
          onChange={(e) => onTimeChange(e.target.value)}
          error={timeError}
          leadingIcon={<Clock className="h-4 w-4" />}
          required
        />
      </div>
    </div>
  );

  if (embedded) {
    return fields;
  }

  return (
    <Card padding="lg" className="space-y-4">
      {fields}
    </Card>
  );
}
