import { useCallback, useMemo, useState } from "react";
import { validateJourney } from "../services/journeyService";
import type { ApiClientError } from "../types/api";
import type {
  JourneyFormErrors,
  JourneyWorkflowStage,
  ValidatedJourney,
} from "../types/journey";
import type { SelectedLocation } from "../types/location";

function getDefaultFutureDateTime(): { date: string; time: string } {
  const tomorrow = new Date(Date.now() + 24 * 60 * 60 * 1000);
  const year = tomorrow.getFullYear();
  const month = String(tomorrow.getMonth() + 1).padStart(2, "0");
  const day = String(tomorrow.getDate()).padStart(2, "0");
  return {
    date: `${year}-${month}-${day}`,
    time: "08:00",
  };
}

export function getLocalTodayDateString(): string {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function buildLocalIsoWithOffset(dateStr: string, timeStr: string): string | null {
  if (!dateStr || !timeStr) return null;
  const [year, month, day] = dateStr.split("-").map(Number);
  const [hours, minutes] = timeStr.split(":").map(Number);
  if (
    !Number.isFinite(year) ||
    !Number.isFinite(month) ||
    !Number.isFinite(day) ||
    !Number.isFinite(hours) ||
    !Number.isFinite(minutes)
  ) {
    return null;
  }

  const localDate = new Date(year, month - 1, day, hours, minutes, 0, 0);
  if (Number.isNaN(localDate.getTime())) return null;

  const offsetMinutes = -localDate.getTimezoneOffset();
  const sign = offsetMinutes >= 0 ? "+" : "-";
  const absMinutes = Math.abs(offsetMinutes);
  const offsetHours = String(Math.floor(absMinutes / 60)).padStart(2, "0");
  const offsetMins = String(absMinutes % 60).padStart(2, "0");

  return `${dateStr}T${timeStr}:00${sign}${offsetHours}:${offsetMins}`;
}

function isValidCoordinates(loc: SelectedLocation | null): boolean {
  if (!loc) return false;
  return (
    Number.isFinite(loc.latitude) &&
    Number.isFinite(loc.longitude) &&
    loc.latitude >= -90 &&
    loc.latitude <= 90 &&
    loc.longitude >= -180 &&
    loc.longitude <= 180
  );
}

export function areLocationsIdentical(
  a: SelectedLocation | null,
  b: SelectedLocation | null
): boolean {
  if (!a || !b) return false;
  if (a.id && b.id && a.id === b.id) return true;
  return (
    Math.abs(a.latitude - b.latitude) < 1e-4 &&
    Math.abs(a.longitude - b.longitude) < 1e-4
  );
}

export function useJourneyForm() {
  const defaults = useMemo(() => getDefaultFutureDateTime(), []);
  const timezone = useMemo(
    () => Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
    []
  );

  const [origin, setOrigin] = useState<SelectedLocation | null>(null);
  const [originQuery, setOriginQuery] = useState("");
  const [destination, setDestination] = useState<SelectedLocation | null>(null);
  const [destinationQuery, setDestinationQuery] = useState("");
  const [departureDate, setDepartureDate] = useState(defaults.date);
  const [departureTime, setDepartureTime] = useState(defaults.time);
  const [loadWeightInput, setLoadWeightInput] = useState("35000");

  const [stage, setStage] = useState<JourneyWorkflowStage>("editing");
  const [validatedJourney, setValidatedJourney] =
    useState<ValidatedJourney | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [touchedErrors, setTouchedErrors] = useState<JourneyFormErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);

  const validationErrors = useMemo<JourneyFormErrors>(() => {
    const errors: JourneyFormErrors = {};

    if (!origin || !isValidCoordinates(origin)) {
      errors.origin = "Select a verified origin from suggestions.";
    }

    if (!destination || !isValidCoordinates(destination)) {
      errors.destination = "Select a verified destination from suggestions.";
    } else if (areLocationsIdentical(origin, destination)) {
      errors.destination = "Destination must be different from origin.";
    }

    const todayStr = getLocalTodayDateString();
    if (!departureDate) {
      errors.departureDate = "Departure date is required.";
    } else if (departureDate < todayStr) {
      errors.departureDate = "Departure date cannot be in the past.";
    }

    if (!departureTime) {
      errors.departureTime = "Departure time is required.";
    } else if (departureDate) {
      const iso = buildLocalIsoWithOffset(departureDate, departureTime);
      if (!iso) {
        errors.departureTime = "Enter a valid departure date and time.";
      } else if (new Date(iso).getTime() <= Date.now()) {
        errors.departureTime = "Departure date and time must be in the future.";
      }
    }

    const parsedWeight = Number(loadWeightInput.replace(/,/g, "").trim());
    if (!loadWeightInput.trim()) {
      errors.loadWeight = "Truck load weight is required.";
    } else if (!Number.isFinite(parsedWeight) || parsedWeight <= 0) {
      errors.loadWeight = "Load weight must be a positive number greater than 0 lb.";
    }

    return errors;
  }, [origin, destination, departureDate, departureTime, loadWeightInput]);

  const isFormValid = Object.keys(validationErrors).length === 0;

  const swapLocations = useCallback(() => {
    setOrigin(destination);
    setOriginQuery(destinationQuery);
    setDestination(origin);
    setDestinationQuery(originQuery);
    setTouchedErrors({});
    setApiError(null);
    if (stage === "confirmed") {
      setStage("editing");
    }
  }, [destination, destinationQuery, origin, originQuery, stage]);

  const handleReview = useCallback(() => {
    setTouchedErrors(validationErrors);
    setApiError(null);
    if (Object.keys(validationErrors).length === 0) {
      setStage("review");
    }
  }, [validationErrors]);

  const handleEdit = useCallback(() => {
    setStage("editing");
    setApiError(null);
  }, []);

  const handleSubmit = useCallback(async () => {
    setTouchedErrors(validationErrors);
    setApiError(null);

    if (
      !isFormValid ||
      !origin ||
      !destination
    ) {
      return;
    }

    const isoDeparture = buildLocalIsoWithOffset(departureDate, departureTime);
    if (!isoDeparture) {
      setTouchedErrors((prev) => ({
        ...prev,
        departureTime: "Invalid departure date or time.",
      }));
      return;
    }

    const numericWeight = Number(loadWeightInput.replace(/,/g, "").trim());
    setIsSubmitting(true);

    try {
      const response = await validateJourney({
        origin,
        destination,
        departure_datetime: isoDeparture,
        departure_timezone: timezone,
        load_weight_lb: numericWeight,
      });

      setValidatedJourney(response.journey);
      setStage("confirmed");
    } catch (err) {
      const clientErr = err as ApiClientError;
      setApiError(clientErr.message);

      const fields = clientErr.detail?.fields;
      if (fields && typeof fields === "object") {
        const mapped: JourneyFormErrors = {};
        if (Array.isArray(fields.origin)) mapped.origin = String(fields.origin[0]);
        if (Array.isArray(fields.destination)) mapped.destination = String(fields.destination[0]);
        if (Array.isArray(fields.departure_datetime)) {
          mapped.departureTime = String(fields.departure_datetime[0]);
        }
        if (Array.isArray(fields.load_weight_lb)) {
          mapped.loadWeight = String(fields.load_weight_lb[0]);
        }
        setTouchedErrors((prev) => ({ ...prev, ...mapped }));
      }
    } finally {
      setIsSubmitting(false);
    }
  }, [
    validationErrors,
    isFormValid,
    origin,
    destination,
    departureDate,
    departureTime,
    loadWeightInput,
    timezone,
  ]);

  return {
    origin,
    setOrigin,
    originQuery,
    setOriginQuery,
    destination,
    setDestination,
    destinationQuery,
    setDestinationQuery,
    departureDate,
    setDepartureDate,
    departureTime,
    setDepartureTime,
    timezone,
    loadWeightInput,
    setLoadWeightInput,
    stage,
    validatedJourney,
    isSubmitting,
    isFormValid,
    validationErrors,
    touchedErrors,
    apiError,
    swapLocations,
    handleReview,
    handleEdit,
    handleSubmit,
  };
}
