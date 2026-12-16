import { CloudRain, CloudSnow, Thermometer, Wind } from "lucide-react";
import type { RiskLevel, SampleWeatherMetric } from "../../types/dashboard";
import { Card } from "../common/Card";
import { StatusBadge, type BadgeTone } from "../common/StatusBadge";

export interface WeatherCardProps {
  metric: SampleWeatherMetric;
}

const WEATHER_ICONS: Record<SampleWeatherMetric["id"], typeof Wind> = {
  wind: Wind,
  rain: CloudRain,
  snow: CloudSnow,
  temperature: Thermometer,
};

const RISK_TONE_MAP: Record<RiskLevel, BadgeTone> = {
  Low: "success",
  Moderate: "warning",
  High: "danger",
  Severe: "danger",
  "No Travel": "danger",
};

export function WeatherCard({ metric }: WeatherCardProps) {
  const Icon = WEATHER_ICONS[metric.id];

  return (
    <Card padding="md" className="flex flex-col justify-between gap-3">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div
            className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#36C5F0]/12 text-[#0E6E91]"
            aria-hidden="true"
          >
            <Icon className="h-4 w-4" />
          </div>
          <div>
            <p className="text-xs font-semibold text-[#263B53]">
              {metric.label}
            </p>
            <p className="text-[11px] text-[#64748B]">
              {metric.sampleLocation}
            </p>
          </div>
        </div>
        <StatusBadge
          label={metric.riskLevel}
          tone={RISK_TONE_MAP[metric.riskLevel]}
        />
      </div>

      <div>
        <p className="font-display text-xl font-bold text-[#101B2D]">
          {metric.value}
        </p>
        <p className="mt-1 text-xs text-[#64748B]">{metric.thresholdNote}</p>
      </div>
    </Card>
  );
}
