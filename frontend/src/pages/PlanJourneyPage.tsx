import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeftRight, CheckCircle2, Compass, Eye, Loader2, Plus } from "lucide-react";
import { Button, Card, ErrorState, SectionHeader } from "../components/common";
import {
  JourneyConfirmation,
  JourneyDateTime,
  JourneyMapPreview,
  JourneyProgress,
  JourneyReview,
  LocationField,
  SavedTruckSelector,
} from "../components/journey";
import { useJourneyForm } from "../hooks/useJourneyForm";

export function PlanJourneyPage() {
  const navigate = useNavigate();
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
  } = useJourneyForm();

  const [selectedTruckId, setSelectedTruckId] = useState("");
  const numericWeight = Number(loadWeightInput.replace(/,/g, "").trim());

  const onCalculateSaferRoutes = async () => {
    const result = await handleCalculateSaferRoutes();
    if (result) {
      navigate("/weather-intelligence", {
        state: {
          validatedJourney: result.journey,
          routes: result.routes,
          weatherAnalysis: result.analysis,
        },
      });
    }
  };

  return (
    <div className="space-y-5">
      {/* Top workflow & action bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <JourneyProgress />
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            setSelectedTruckId("");
            resetForm();
          }}
          leftIcon={<Plus className="h-3.5 w-3.5" />}
        >
          Plan New Route
        </Button>
      </div>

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
              truckProfile={truckProfile}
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
          {/* Left 2 columns: Single Unified Plan a Safer Truck Route Card */}
          <div className="space-y-6 xl:col-span-2">
            <Card padding="lg" className="space-y-5">
              <SectionHeader
                title="Plan a Safer Truck Route"
                subtitle="Select your vehicle and corridor to generate and compare candidate routes."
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

              {/* 1. Saved Truck Selector */}
              <SavedTruckSelector
                embedded
                selectedTruckId={selectedTruckId}
                onSelectTruck={(profileId, profile) => {
                  setSelectedTruckId(profileId);
                  if (profile) {
                    setTruckProfile(profile);
                  }
                }}
              />

              {/* 2. Source & Destination Locations */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <LocationField
                  label="Source Location *"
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
                  label="Destination Location *"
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

              {/* 3. Departure Date & Time */}
              <JourneyDateTime
                embedded
                departureDate={departureDate}
                departureTime={departureTime}
                timezone={timezone}
                dateError={touchedErrors.departureDate ?? validationErrors.departureDate}
                timeError={touchedErrors.departureTime ?? validationErrors.departureTime}
                onDateChange={setDepartureDate}
                onTimeChange={setDepartureTime}
              />

              {/* 4. Pipeline Progress & Primary CTA */}
              {pipelineStep ? (
                <div
                  role="status"
                  className="flex items-center gap-2.5 rounded-lg border border-[#36C5F0]/40 bg-[#36C5F0]/10 px-3.5 py-2.5 text-xs font-semibold text-[#101B2D]"
                >
                  <Loader2 className="h-4 w-4 animate-spin text-[#0284C7]" />
                  <span>{pipelineStep}</span>
                </div>
              ) : null}

              <Button
                variant="primary"
                size="lg"
                className="w-full"
                onClick={() => {
                  void onCalculateSaferRoutes();
                }}
                disabled={!isFormValid || isSubmitting}
                leftIcon={
                  isSubmitting && pipelineStep ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Compass className="h-4 w-4" />
                  )
                }
              >
                {isSubmitting && pipelineStep
                  ? "Calculating Safer Routes..."
                  : "Calculate Safer Routes"}
              </Button>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E8F0] pt-3">
                <p className="text-xs text-[#475569]">
                  {isFormValid
                    ? "Click Calculate Safer Routes above, or review/validate step-by-step."
                    : "Select verified source and destination locations to continue."}
                </p>

                <div className="flex flex-wrap items-center gap-2.5">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={handleReview}
                    disabled={!isFormValid || isSubmitting}
                    leftIcon={<Eye className="h-4 w-4" />}
                  >
                    Review Journey
                  </Button>

                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      void handleSubmit();
                    }}
                    disabled={!isFormValid || isSubmitting}
                    leftIcon={<CheckCircle2 className="h-4 w-4" />}
                  >
                    {isSubmitting && !pipelineStep ? "Validating..." : "Validate & Submit"}
                  </Button>
                </div>
              </div>
            </Card>
          </div>

          {/* Right column: Location Map Preview */}
          <div>
            <JourneyMapPreview origin={origin} destination={destination} />
          </div>
        </div>
      )}
    </div>
  );
}
