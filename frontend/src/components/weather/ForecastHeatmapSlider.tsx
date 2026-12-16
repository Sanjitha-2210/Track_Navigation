import { useId } from "react";
import { CloudRain, CloudSnow, Thermometer, Wind } from "lucide-react";
import type { HeatmapHour } from "../../types/weather";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge } from "../common/StatusBadge";

export interface ForecastHeatmapSliderProps {
  hours: HeatmapHour[];
  selectedIndex: number;
  onChangeIndex: (index: number) => void;
}

export function ForecastHeatmapSlider({
  hours,
  selectedIndex,
  onChangeIndex,
}: ForecastHeatmapSliderProps) {
  const sliderId = useId();
  if (hours.length === 0) return null;

  const safeIdx = Math.min(selectedIndex, hours.length - 1);
  const current = hours[safeIdx];

  return (
    <Card padding="lg" className="space-y-4">
      <SectionHeader
        title="0–48 Hour Weather Forecast Slider"
        subtitle="Scrub across the 48-hour corridor forecast window to inspect peak weather intensity."
        badge={<StatusBadge label={`+${current.hour_offset}h UTC`} tone="info" />}
      />

      <div className="space-y-2">
        <label
          htmlFor={sliderId}
          className="flex items-center justify-between text-xs font-semibold text-[#263B53]"
        >
          <span>Forecast Horizon: +{current.hour_offset} hours</span>
          <span className="font-mono text-[#64748B]">{current.timestamp_utc}</span>
        </label>
        <input
          id={sliderId}
          type="range"
          min={0}
          max={hours.length - 1}
          value={safeIdx}
          onChange={(e) => onChangeIndex(Number(e.target.value))}
          className="h-2 w-full cursor-pointer accent-[#36C5F0]"
        />
        <div className="flex justify-between text-[11px] text-[#64748B]">
          <span>0h</span>
          <span>12h</span>
          <span>24h</span>
          <span>36h</span>
          <span>48h</span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3">
          <div className="flex items-center gap-1.5 text-xs text-[#64748B]">
            <Wind className="h-3.5 w-3.5 text-[#0E6E91]" aria-hidden="true" />
            <span>Peak Gusts</span>
          </div>
          <p className="mt-1 font-display text-lg font-bold text-[#101B2D]">
            {current.max_wind_gusts_mph} mph
          </p>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3">
          <div className="flex items-center gap-1.5 text-xs text-[#64748B]">
            <CloudRain className="h-3.5 w-3.5 text-[#0E6E91]" aria-hidden="true" />
            <span>Peak Rain</span>
          </div>
          <p className="mt-1 font-display text-lg font-bold text-[#101B2D]">
            {current.max_rain_in_hr} in/hr
          </p>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3">
          <div className="flex items-center gap-1.5 text-xs text-[#64748B]">
            <CloudSnow className="h-3.5 w-3.5 text-[#0E6E91]" aria-hidden="true" />
            <span>Peak Snow</span>
          </div>
          <p className="mt-1 font-display text-lg font-bold text-[#101B2D]">
            {current.max_snowfall_in_hr} in/hr
          </p>
        </div>

        <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3">
          <div className="flex items-center gap-1.5 text-xs text-[#64748B]">
            <Thermometer className="h-3.5 w-3.5 text-[#0E6E91]" aria-hidden="true" />
            <span>Avg Temp</span>
          </div>
          <p className="mt-1 font-display text-lg font-bold text-[#101B2D]">
            {current.avg_temp_f} °F
          </p>
        </div>
      </div>

      <p className="text-right text-[11px] text-[#64748B]">
        <a
          href="https://open-meteo.com/"
          target="_blank"
          rel="noopener noreferrer"
          className="underline hover:text-[#101B2D]"
        >
          Weather data by Open-Meteo.com (CC BY 4.0)
        </a>
      </p>
    </Card>
  );
}
