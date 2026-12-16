import { ArrowLeftRight, CheckCircle2, Eye } from "lucide-react";
import { Button, Card, ErrorState, SectionHeader } from "../components/common";
import {
  JourneyConfirmation,
  JourneyDateTime,
  JourneyMapPreview,
  JourneyProgress,
  JourneyReview,
  LoadWeightInput,
  LocationField,
} from "../components/journey";
import { useJourneyForm } from "../hooks/useJourneyForm";

export function PlanJourneyPage() {
  const {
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
  } = useJourneyForm();

  const numericWeight = Number(loadWeightInput.replace(/,/g, "").trim());

  return (
    <div className="space-y-6">
      {/* Header */}
      <header className="space-y-1">
        <h1 className="font-display text-2xl font-extrabold tracking-tight text-[#101B2D] sm:text-3xl">
          Plan Your Journey
        </h1>
        <p className="text-sm text-[#475569]">
          Configure your trip and prepare for intelligent weather-aware route
          analysis.
        </p>
      </header>

      {/* 4-Step Progress */}
      <JourneyProgress />

      {/* Backend API validation error */}
      {apiError ? (
        <ErrorState
          title="Journey Validation Error"
          message={apiError}
        />
      ) : null}

      {stage === "confirmed" && validatedJourney ? (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <div className="xl:col-span-2">
            <JourneyConfirmation
              journey={validatedJourney}
              onEdit={handleEdit}
            />
          </div>
          <div>
            <JourneyMapPreview
              origin={validatedJourney.origin}
              destination={validatedJourney.destination}
            />
          </div>
        </div>
      ) : stage === "review" && origin && destination ? (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <div className="xl:col-span-2">
            <JourneyReview
              origin={origin}
              destination={destination}
              departureDate={departureDate}
              departureTime={departureTime}
              timezone={timezone}
              loadWeightLb={numericWeight}
              isSubmitting={isSubmitting}
              isFormValid={isFormValid}
              onEdit={handleEdit}
              onSubmit={() => {
                void handleSubmit();
              }}
            />
          </div>
          <div>
            <JourneyMapPreview origin={origin} destination={destination} />
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          {/* Left 2 columns: Journey inputs */}
          <div className="space-y-6 xl:col-span-2">
            {/* Origin & Destination Card */}
            <Card padding="lg" className="space-y-5">
              <SectionHeader
                title="Origin & Destination"
                subtitle="Search and select verified locations powered by Geoapify Geocoding."
                action={
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={swapLocations}
                    disabled={!origin && !destination && !originQuery && !destinationQuery}
                    leftIcon={<ArrowLeftRight className="h-3.5 w-3.5" />}
                  >
                    Swap Locations
                  </Button>
                }
              />

              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                <LocationField
                  label="Origin Location"
                  placeholder="Enter pickup location"
                  query={originQuery}
                  selectedLocation={origin}
                  error={touchedErrors.origin}
                  onQueryChange={(next) => {
                    setOriginQuery(next);
                    if (origin && next !== origin.name) {
                      setOrigin(null);
                    }
                  }}
                  onSelectLocation={(loc) => {
                    setOrigin(loc);
                    setOriginQuery(loc.name);
                  }}
                  onClear={() => {
                    setOrigin(null);
                    setOriginQuery("");
                  }}
                />

                <LocationField
                  label="Destination Location"
                  placeholder="Enter delivery destination"
                  query={destinationQuery}
                  selectedLocation={destination}
                  error={
                    touchedErrors.destination ??
                    (origin && destination ? validationErrors.destination : undefined)
                  }
                  onQueryChange={(next) => {
                    setDestinationQuery(next);
                    if (destination && next !== destination.name) {
                      setDestination(null);
                    }
                  }}
                  onSelectLocation={(loc) => {
                    setDestination(loc);
                    setDestinationQuery(loc.name);
                  }}
                  onClear={() => {
                    setDestination(null);
                    setDestinationQuery("");
                  }}
                />
              </div>
            </Card>

            {/* Departure Scheduling */}
            <JourneyDateTime
              departureDate={departureDate}
              departureTime={departureTime}
              timezone={timezone}
              dateError={touchedErrors.departureDate ?? validationErrors.departureDate}
              timeError={touchedErrors.departureTime ?? validationErrors.departureTime}
              onDateChange={setDepartureDate}
              onTimeChange={setDepartureTime}
            />

            {/* Truck Load Configuration */}
            <LoadWeightInput
              value={loadWeightInput}
              error={touchedErrors.loadWeight ?? validationErrors.loadWeight}
              onChange={setLoadWeightInput}
            />

            {/* Actions bar */}
            <Card padding="md">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-[#475569]">
                  {isFormValid
                    ? "All journey fields are valid. Review details or submit directly."
                    : "Select verified origin and destination locations and complete all required fields."}
                </p>

                <div className="flex flex-wrap items-center gap-3">
                  <Button
                    variant="outline"
                    size="md"
                    onClick={handleReview}
                    disabled={!isFormValid || isSubmitting}
                    leftIcon={<Eye className="h-4 w-4" />}
                  >
                    Review Journey
                  </Button>

                  <Button
                    variant="secondary"
                    size="md"
                    onClick={() => {
                      void handleSubmit();
                    }}
                    disabled={!isFormValid || isSubmitting}
                    leftIcon={<CheckCircle2 className="h-4 w-4" />}
                  >
                    {isSubmitting ? "Validating..." : "Validate & Submit"}
                  </Button>
                </div>
              </div>
            </Card>
          </div>

          {/* Right column: Map Preview */}
          <div>
            <JourneyMapPreview origin={origin} destination={destination} />
          </div>
        </div>
      )}
    </div>
  );
}
