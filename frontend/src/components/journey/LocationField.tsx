import { CheckCircle2, MapPin } from "lucide-react";
import type { SelectedLocation } from "../../types/location";
import { LocationAutocomplete } from "./LocationAutocomplete";

export interface LocationFieldProps {
  label: string;
  placeholder: string;
  query: string;
  selectedLocation: SelectedLocation | null;
  error?: string;
  onQueryChange: (nextQuery: string) => void;
  onSelectLocation: (location: SelectedLocation) => void;
  onClear: () => void;
}

export function LocationField({
  label,
  placeholder,
  query,
  selectedLocation,
  error,
  onQueryChange,
  onSelectLocation,
  onClear,
}: LocationFieldProps) {
  return (
    <div className="space-y-2">
      <LocationAutocomplete
        label={label}
        placeholder={placeholder}
        query={query}
        selectedLocation={selectedLocation}
        error={error}
        onQueryChange={onQueryChange}
        onSelectLocation={onSelectLocation}
        onClear={onClear}
      />

      {selectedLocation ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#16A36A]/25 bg-[#16A36A]/8 px-3 py-2 text-xs">
          <div className="flex items-center gap-1.5 min-w-0 text-[#117A4F]">
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span className="truncate font-semibold">
              {[selectedLocation.city, selectedLocation.state, selectedLocation.country]
                .filter(Boolean)
                .join(", ") || selectedLocation.name}
            </span>
          </div>
          <span className="font-mono text-[11px] text-[#263B53]">
            {selectedLocation.latitude.toFixed(4)}, {selectedLocation.longitude.toFixed(4)}
          </span>
        </div>
      ) : (
        <p className="flex items-center gap-1.5 text-[11px] text-[#64748B]">
          <MapPin className="h-3 w-3 shrink-0" aria-hidden="true" />
          <span>Type at least 2 characters and select a verified suggestion.</span>
        </p>
      )}
    </div>
  );
}
