import { Weight } from "lucide-react";
import { Card } from "../common/Card";
import { Input } from "../common/Input";
import { SectionHeader } from "../common/SectionHeader";

const WEIGHT_PRESETS = [10000, 20000, 30000, 40000, 45000] as const;

export interface LoadWeightInputProps {
  value: string;
  error?: string;
  onChange: (nextValue: string) => void;
}

export function LoadWeightInput({
  value,
  error,
  onChange,
}: LoadWeightInputProps) {
  const numericValue = Number(value.replace(/,/g, "").trim());
  const formattedPreview =
    Number.isFinite(numericValue) && numericValue > 0
      ? `${numericValue.toLocaleString("en-US")} lb`
      : "—";

  return (
    <Card padding="lg" className="space-y-4">
      <SectionHeader
        title="Truck Load Configuration"
        subtitle="Enter cargo weight in pounds (lb). Used by the weather risk engine in later modules."
        badge={
          <span className="rounded-full border border-[#36C5F0]/35 bg-[#36C5F0]/12 px-2.5 py-0.5 text-xs font-semibold text-[#0E6E91]">
            {formattedPreview}
          </span>
        }
      />

      <div className="space-y-3">
        <div className="relative">
          <Input
            label="Cargo / Load Weight (lb)"
            name="loadWeight"
            type="text"
            inputMode="decimal"
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder="e.g., 35000"
            error={error}
            leadingIcon={<Weight className="h-4 w-4" />}
            hint="Enter any positive cargo weight in pounds (lb)."
            required
          />
        </div>

        <div className="space-y-1.5">
          <p className="text-xs font-medium text-[#64748B]">
            Quick-select convenience presets:
          </p>
          <div className="flex flex-wrap gap-2">
            {WEIGHT_PRESETS.map((preset) => {
              const isSelected = numericValue === preset;
              return (
                <button
                  key={preset}
                  type="button"
                  onClick={() => onChange(String(preset))}
                  className={`min-h-[36px] rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                    isSelected
                      ? "border-[#101B2D] bg-[#101B2D] text-white"
                      : "border-[#CBD5E1] bg-white text-[#263B53] hover:bg-[#F4F7FB]"
                  }`}
                >
                  {preset.toLocaleString("en-US")} lb
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </Card>
  );
}
