import type { RiskLevel, WeatherCheckpoint } from "../../types/weather";
import { Card } from "../common/Card";
import { SectionHeader } from "../common/SectionHeader";
import { StatusBadge, type BadgeTone } from "../common/StatusBadge";

export interface CheckpointTimelineProps {
  routeName: string;
  checkpoints: WeatherCheckpoint[];
  intervalMiles: number;
}

const RISK_TONE: Record<RiskLevel, BadgeTone> = {
  Low: "success",
  Moderate: "warning",
  High: "danger",
  Severe: "danger",
  "No Travel": "danger",
};

export function CheckpointTimeline({
  routeName,
  checkpoints,
  intervalMiles,
}: CheckpointTimelineProps) {
  return (
    <Card padding="lg" className="space-y-4">
      <SectionHeader
        title={`Weather Checkpoints — ${routeName}`}
        subtitle={`Sampled every ${intervalMiles} miles with ETA-matched Open-Meteo forecasts.`}
        badge={<StatusBadge label={`${checkpoints.length} Checkpoints`} tone="navy" />}
      />

      <div className="overflow-x-auto">
        <table className="w-full min-w-[680px] text-left text-xs">
          <thead>
            <tr className="border-b border-[#E2E8F0] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              <th scope="col" className="py-2.5 pr-3">Mile</th>
              <th scope="col" className="py-2.5 pr-3">ETA</th>
              <th scope="col" className="py-2.5 pr-3">Wind Gusts</th>
              <th scope="col" className="py-2.5 pr-3">Rain</th>
              <th scope="col" className="py-2.5 pr-3">Snow</th>
              <th scope="col" className="py-2.5 pr-3">Temp</th>
              <th scope="col" className="py-2.5 pr-3">Risk</th>
              <th scope="col" className="py-2.5">Assessment</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#F1F5F9]">
            {checkpoints.map((cp) => {
              const eta = new Date(cp.eta_datetime).toLocaleString(undefined, {
                month: "short",
                day: "numeric",
                hour: "2-digit",
                minute: "2-digit",
              });
              return (
                <tr key={cp.checkpoint_index} className="hover:bg-[#F8FAFC]">
                  <td className="py-2.5 pr-3 font-mono font-semibold text-[#101B2D]">
                    {cp.mile_marker} mi
                  </td>
                  <td className="py-2.5 pr-3 text-[#475569]">{eta}</td>
                  <td className="py-2.5 pr-3 font-medium text-[#101B2D]">
                    {cp.weather.wind_gusts_mph} mph
                  </td>
                  <td className="py-2.5 pr-3 text-[#475569]">
                    {cp.weather.rain_in_hr} in/hr
                  </td>
                  <td className="py-2.5 pr-3 text-[#475569]">
                    {cp.weather.snowfall_in_hr} in/hr
                  </td>
                  <td className="py-2.5 pr-3 text-[#475569]">
                    {cp.weather.temperature_f} °F
                  </td>
                  <td className="py-2.5 pr-3">
                    <StatusBadge
                      label={cp.risk.risk_level}
                      tone={RISK_TONE[cp.risk.risk_level]}
                      dot
                    />
                  </td>
                  <td className="py-2.5 text-[#475569]">
                    {cp.risk.reasons.join("; ")}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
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
