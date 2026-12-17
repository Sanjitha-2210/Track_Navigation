import { useCallback, useMemo, useState } from "react";
import { useActiveJourney } from "../context/ActiveJourneyContext";
import { validateJourney } from "../services/journeyService";
import { generateRoutes } from "../services/routeService";
import { analyzeWeatherAndRisk } from "../services/weatherService";
import type { ApiClientError } from "../types/api";
import type {
  JourneyFormErrors,
  JourneyWorkflowStage,
  TruckProfileInput,
  ValidatedJourney,
} from "../types/journey";
import type { SelectedLocation } from "../types/location";
import type { RouteOption } from "../types/route";
import type { WeatherAnalyzeResponse } from "../types/weather";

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
  const {
    setActiveJourney,
    setActiveRoutes,
    setWeatherAnalysis,
  } = useActiveJourney();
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
  const [loadWeightInput, setLoadWeightInput] = useState("44092");
  const [truckProfile, setTruckProfileState] = useState<TruckProfileInput>({
    truck_type: "semi_trailer",
    height_m: 4.0,
    width_m: 2.5,
    length_m: 16.0,
    tare_weight_kg: 8000,
    payload_capacity_kg: 22000,
    actual_payload_kg: 12000,
    axle_count: 5,
    max_axle_load_kg: null,
    is_loaded: true,
  });

  const setTruckProfile = useCallback((next: TruckProfileInput) => {
    setTruckProfileState(next);
    const effectiveKg = next.is_loaded
      ? next.tare_weight_kg + next.actual_payload_kg
      : next.tare_weight_kg;
    if (Number.isFinite(effectiveKg) && effectiveKg > 0) {
      setLoadWeightInput(String(Math.round(effectiveKg / 0.45359237)));
    }
  }, []);

  const [stage, setStage] = useState<JourneyWorkflowStage>("editing");
  const [validatedJourney, setValidatedJourney] =
    useState<ValidatedJourney | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [pipelineStep, setPipelineStep] = useState<string | null>(null);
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

    if (
      !Number.isFinite(truckProfile.height_m) ||
      truckProfile.height_m < 1 ||
      truckProfile.height_m > 6.5
    ) {
      errors.general = "Truck height must be between 1.0 m and 6.5 m.";
    } else if (
      !Number.isFinite(truckProfile.width_m) ||
      truckProfile.width_m < 1 ||
      truckProfile.width_m > 4.5
    ) {
      errors.general = "Truck width must be between 1.0 m and 4.5 m.";
    } else if (
      !Number.isFinite(truckProfile.length_m) ||
      truckProfile.length_m < 2 ||
      truckProfile.length_m > 30
    ) {
      errors.general = "Truck length must be between 2.0 m and 30.0 m.";
    } else if (
      !Number.isFinite(truckProfile.tare_weight_kg) ||
      truckProfile.tare_weight_kg <= 0
    ) {
      errors.general = "Truck tare weight must be greater than 0 kg.";
    } else if (
      truckProfile.is_loaded &&
      truckProfile.payload_capacity_kg > 0 &&
      truckProfile.actual_payload_kg > truckProfile.payload_capacity_kg
    ) {
      errors.general = "Actual payload cannot exceed payload capacity.";
    } else if (
      !Number.isFinite(truckProfile.axle_count) ||
      truckProfile.axle_count < 2 ||
      truckProfile.axle_count > 12
    ) {
      errors.general = "Axle count must be between 2 and 12.";
    }

    return errors;
  }, [origin, destination, departureDate, departureTime, loadWeightInput, truckProfile]);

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
        truck_profile: truckProfile,
      });

      setValidatedJourney(response.journey);
      setActiveJourney(response.journey);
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
    truckProfile,
    timezone,
    setActiveJourney,
  ]);

  const handleCalculateSaferRoutes = useCallback(async (): Promise<{
    journey: ValidatedJourney;
    routes: RouteOption[];
    analysis: WeatherAnalyzeResponse;
  } | null> => {
    if (isSubmitting) {
      return null;
    }
    setTouchedErrors(validationErrors);
    setApiError(null);

    if (!isFormValid || !origin || !destination) {
      return null;
    }

    const isoDeparture = buildLocalIsoWithOffset(departureDate, departureTime);
    if (!isoDeparture) {
      setTouchedErrors((prev) => ({
        ...prev,
        departureTime: "Invalid departure date or time.",
      }));
      return null;
    }

    const numericWeight = Number(loadWeightInput.replace(/,/g, "").trim());
    const controller = new AbortController();
    setIsSubmitting(true);

    try {
      setPipelineStep("1/3 · Validating truck specs & journey inputs...");
      const valRes = await validateJourney({
        origin,
        destination,
        departure_datetime: isoDeparture,
        departure_timezone: timezone,
        load_weight_lb: numericWeight,
        truck_profile: truckProfile,
      });

      const journey = valRes.journey;
      setValidatedJourney(journey);
      setActiveJourney(journey);

      setPipelineStep("2/3 · Computing truck-aware routes & road restrictions...");
      const routeRes = await generateRoutes(journey, { signal: controller.signal });
      setActiveRoutes(routeRes.routes);

      setPipelineStep(
        "3/3 · Analyzing checkpoints, weather & overall truck safety..."
      );
      const analysis = await analyzeWeatherAndRisk({
        journey,
        routes: routeRes.routes,
        intervalMiles: 25,
      });
      setWeatherAnalysis(analysis);

      return { journey, routes: routeRes.routes, analysis };
    } catch (err) {
      const clientErr = err as ApiClientError;
      if (clientErr.kind !== "cancelled") {
        setApiError(clientErr.message);
      }
      return null;
    } finally {
      setPipelineStep(null);
      setIsSubmitting(false);
    }
  }, [
    isSubmitting,
    validationErrors,
    isFormValid,
    origin,
    destination,
    departureDate,
    departureTime,
    loadWeightInput,
    truckProfile,
    timezone,
    setActiveJourney,
    setActiveRoutes,
    setWeatherAnalysis,
  ]);

  const resetForm = useCallback(() => {
    setOrigin(null);
    setOriginQuery("");
    setDestination(null);
    setDestinationQuery("");
    setStage("editing");
    setValidatedJourney(null);
    setTouchedErrors({});
    setApiError(null);
    setPipelineStep(null);
  }, []);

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
    truckProfile,
    setTruckProfile,
    stage,
    validatedJourney,
    isSubmitting,
    pipelineStep,
    isFormValid,
    validationErrors,
    touchedErrors,
    apiError,
    swapLocations,
    handleReview,
    handleEdit,
    handleSubmit,
    handleCalculateSaferRoutes,
    resetForm,
  };
}
