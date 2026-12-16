import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { AlertCircle, Loader2, MapPin, RefreshCw, Search, X } from "lucide-react";
import { useLocationSearch } from "../../hooks/useLocationSearch";
import type { LocationSuggestion, SelectedLocation } from "../../types/location";

export interface LocationAutocompleteProps {
  label: string;
  placeholder: string;
  query: string;
  selectedLocation: SelectedLocation | null;
  error?: string;
  onQueryChange: (nextQuery: string) => void;
  onSelectLocation: (location: SelectedLocation) => void;
  onClear: () => void;
}

export function LocationAutocomplete({
  label,
  placeholder,
  query,
  selectedLocation,
  error,
  onQueryChange,
  onSelectLocation,
  onClear,
}: LocationAutocompleteProps) {
  const inputId = useId();
  const listboxId = `${inputId}-listbox`;
  const errorId = error ? `${inputId}-error` : undefined;

  const containerRef = useRef<HTMLDivElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);

  const {
    results,
    isLoading,
    error: searchError,
    hasSearched,
    triggerSearch,
    clearSearch,
    retrySearch,
  } = useLocationSearch();

  useEffect(() => {
    const handleOutsideClick = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  const selectSuggestion = (item: LocationSuggestion) => {
    onSelectLocation({
      id: item.id,
      name: item.title,
      address: item.address,
      city: item.city,
      state: item.state,
      country: item.country,
      latitude: item.latitude,
      longitude: item.longitude,
    });
    setIsOpen(false);
    setActiveIndex(-1);
    clearSearch();
  };

  const handleInputChange = (nextValue: string) => {
    onQueryChange(nextValue);
    setActiveIndex(-1);
    if (nextValue.trim().length >= 2) {
      setIsOpen(true);
      triggerSearch(nextValue);
    } else {
      setIsOpen(false);
      clearSearch();
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (!isOpen && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
      if (results.length > 0) {
        setIsOpen(true);
        setActiveIndex(0);
      }
      return;
    }

    if (event.key === "Escape") {
      setIsOpen(false);
      setActiveIndex(-1);
      return;
    }

    if (!isOpen || results.length === 0) return;

    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((prev) => (prev + 1) % results.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((prev) => (prev <= 0 ? results.length - 1 : prev - 1));
    } else if (event.key === "Enter" && activeIndex >= 0) {
      event.preventDefault();
      const chosen = results[activeIndex];
      if (chosen) {
        selectSuggestion(chosen);
      }
    }
  };

  const showDropdown =
    isOpen && (isLoading || hasSearched || searchError !== null);

  return (
    <div ref={containerRef} className="relative flex flex-col gap-1.5">
      <label
        htmlFor={inputId}
        className="text-xs font-semibold tracking-wide text-[#263B53]"
      >
        {label}
      </label>

      <div className="relative flex items-center">
        <Search
          className="pointer-events-none absolute left-3 h-4 w-4 text-[#64748B]"
          aria-hidden="true"
        />

        <input
          id={inputId}
          type="text"
          role="combobox"
          aria-expanded={showDropdown}
          aria-controls={listboxId}
          aria-autocomplete="list"
          aria-activedescendant={
            activeIndex >= 0 ? `${listboxId}-option-${activeIndex}` : undefined
          }
          aria-invalid={error ? "true" : undefined}
          aria-describedby={errorId}
          value={query}
          onChange={(e) => handleInputChange(e.target.value)}
          onFocus={() => {
            if (results.length > 0 || searchError) {
              setIsOpen(true);
            }
          }}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          autoComplete="off"
          className={`min-h-[44px] w-full rounded-lg border bg-white pl-9 pr-16 text-sm text-[#101B2D] placeholder:text-[#94A3B8] transition-colors ${
            error
              ? "border-[#E24B4B]"
              : selectedLocation
                ? "border-[#16A36A]"
                : "border-[#CBD5E1] hover:border-[#94A3B8]"
          }`}
        />

        <div className="absolute right-2 flex items-center gap-1">
          {isLoading ? (
            <Loader2
              className="h-4 w-4 animate-spin text-[#36C5F0]"
              aria-label="Searching locations"
            />
          ) : null}
          {query ? (
            <button
              type="button"
              onClick={() => {
                clearSearch();
                onClear();
                setIsOpen(false);
                setActiveIndex(-1);
              }}
              aria-label={`Clear ${label.toLowerCase()}`}
              className="flex h-7 w-7 items-center justify-center rounded-md text-[#64748B] hover:bg-[#F1F5F9] hover:text-[#101B2D] cursor-pointer"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          ) : null}
        </div>
      </div>

      {error ? (
        <p id={errorId} className="text-xs font-medium text-[#E24B4B]">
          {error}
        </p>
      ) : null}

      {showDropdown ? (
        <div
          id={listboxId}
          role="listbox"
          aria-label={`${label} suggestions`}
          className="absolute left-0 right-0 top-[calc(100%+4px)] z-30 max-h-72 overflow-y-auto rounded-xl border border-[#CBD5E1] bg-white shadow-lg"
        >
          {isLoading ? (
            <div className="space-y-2 p-3" aria-busy="true">
              <div className="h-10 animate-pulse rounded-lg bg-[#F1F5F9]" />
              <div className="h-10 animate-pulse rounded-lg bg-[#F1F5F9]" />
            </div>
          ) : searchError ? (
            <div className="flex flex-col gap-2 p-3 text-xs">
              <div className="flex items-start gap-2 text-[#B82D2D]">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{searchError.message}</span>
              </div>
              <div>
                <button
                  type="button"
                  onClick={() => retrySearch(query)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1 text-xs font-semibold text-[#101B2D] hover:bg-[#F4F7FB] cursor-pointer"
                >
                  <RefreshCw className="h-3 w-3" aria-hidden="true" />
                  Retry Search
                </button>
              </div>
            </div>
          ) : results.length === 0 ? (
            <div className="p-3 text-xs text-[#64748B]">
              No matching locations found for &ldquo;{query.trim()}&rdquo;. Try a city, state, or address.
            </div>
          ) : (
            <ul className="divide-y divide-[#F1F5F9] py-1">
              {results.map((item, idx) => {
                const isActive = idx === activeIndex;
                const regionParts = [item.city, item.state, item.country]
                  .filter(Boolean)
                  .join(", ");
                return (
                  <li
                    key={`${item.id}-${idx}`}
                    id={`${listboxId}-option-${idx}`}
                    role="option"
                    aria-selected={isActive}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      selectSuggestion(item);
                    }}
                    onMouseEnter={() => setActiveIndex(idx)}
                    className={`flex cursor-pointer items-start gap-2.5 px-3 py-2.5 text-left transition-colors ${
                      isActive ? "bg-[#36C5F0]/12" : "hover:bg-[#F8FAFC]"
                    }`}
                  >
                    <MapPin
                      className="mt-0.5 h-4 w-4 shrink-0 text-[#0E6E91]"
                      aria-hidden="true"
                    />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-semibold text-[#101B2D]">
                        {item.title}
                      </p>
                      <p className="truncate text-xs text-[#64748B]">
                        {regionParts || item.address}
                      </p>
                    </div>
                    <span className="shrink-0 rounded bg-[#F1F5F9] px-1.5 py-0.5 font-mono text-[10px] text-[#475569]">
                      {item.latitude.toFixed(2)}, {item.longitude.toFixed(2)}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}
