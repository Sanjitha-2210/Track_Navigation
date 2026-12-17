import { useCallback, useEffect, useState } from "react";
import { Edit3, Loader2, Plus, Save, Trash2, Truck } from "lucide-react";
import {
  Button,
  Card,
  ErrorState,
  SectionHeader,
  StatusBadge,
} from "../components/common";
import {
  TRUCK_TYPE_OPTIONS,
  getTruckTypeLabel,
} from "../components/journey/TruckProfileForm";
import {
  createSavedTruckProfile,
  deleteSavedTruckProfile,
  listSavedTruckProfiles,
  updateSavedTruckProfile,
} from "../services/truckProfileService";
import type { ApiClientError } from "../types/api";
import type {
  SavedTruckProfile,
  SavedTruckProfilePayload,
  TruckType,
} from "../types/journey";

const DEFAULT_FORM_STATE: SavedTruckProfilePayload = {
  name: "",
  truck_type: "semi_trailer",
  height_m: 4.2,
  width_m: 2.5,
  length_m: 16.5,
  tare_weight_kg: 14000,
  payload_capacity_kg: 28000,
  actual_payload_kg: 28000,
  axle_count: 6,
  max_axle_load_kg: null,
  is_loaded: true,
};

function formatTonnes(kg: number | null | undefined): string {
  if (kg === null || kg === undefined || !Number.isFinite(kg)) return "—";
  const tonnes = kg / 1000;
  return Number.isInteger(tonnes) ? `${tonnes} t` : `${tonnes.toFixed(1)} t`;
}

export function TruckProfilesPage() {
  const [profiles, setProfiles] = useState<SavedTruckProfile[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<SavedTruckProfilePayload>(DEFAULT_FORM_STATE);
  const [formError, setFormError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const fetchProfiles = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const items = await listSavedTruckProfiles();
      setProfiles(items);
    } catch (err) {
      const apiErr = err as ApiClientError;
      setLoadError(apiErr?.message || "Failed to load saved truck profiles.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchProfiles();
  }, [fetchProfiles]);

  const effectiveGvwKg = form.is_loaded
    ? form.tare_weight_kg + form.actual_payload_kg
    : form.tare_weight_kg;

  const updateNum = (field: keyof SavedTruckProfilePayload, raw: string) => {
    const val = Number(raw);
    setForm((prev) => ({
      ...prev,
      [field]: Number.isFinite(val) ? val : 0,
    }));
  };

  const resetForm = () => {
    setEditingId(null);
    setForm(DEFAULT_FORM_STATE);
    setFormError(null);
  };

  const handleEdit = (tp: SavedTruckProfile) => {
    setEditingId(tp.id);
    setFormError(null);
    setForm({
      name: tp.name,
      truck_type: tp.truck_type,
      height_m: tp.height_m ?? 4.0,
      width_m: tp.width_m ?? 2.5,
      length_m: tp.length_m ?? 16.0,
      tare_weight_kg: tp.tare_weight_kg ?? 8000,
      payload_capacity_kg: tp.payload_capacity_kg ?? 22000,
      actual_payload_kg: tp.actual_payload_kg ?? 0,
      axle_count: tp.axle_count ?? 5,
      max_axle_load_kg: tp.max_axle_load_kg ?? null,
      is_loaded: tp.is_loaded,
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    if (!form.name.trim()) {
      setFormError("Registration ID (number plate) is required.");
      return;
    }
    const normalizedName = form.name.trim().toLowerCase();
    const duplicate = profiles.some(
      (p) => p.id !== editingId && p.name.trim().toLowerCase() === normalizedName
    );
    if (duplicate) {
      setFormError("A truck profile with this Registration ID already exists.");
      return;
    }
    if (form.height_m <= 0 || form.width_m <= 0 || form.length_m <= 0) {
      setFormError("Height, width, and length must all be greater than 0.");
      return;
    }
    if (form.tare_weight_kg <= 0 || form.payload_capacity_kg <= 0) {
      setFormError("Tare weight and payload capacity must be greater than 0.");
      return;
    }
    if (form.is_loaded && form.actual_payload_kg > form.payload_capacity_kg) {
      setFormError("Actual payload cannot exceed payload capacity.");
      return;
    }

    setIsSaving(true);
    try {
      const payload: SavedTruckProfilePayload = {
        ...form,
        name: form.name.trim(),
        actual_payload_kg: form.is_loaded ? form.actual_payload_kg : 0,
      };
      if (editingId) {
        const updated = await updateSavedTruckProfile(editingId, payload);
        setProfiles((prev) =>
          prev.map((item) => (item.id === editingId ? updated : item))
        );
      } else {
        const created = await createSavedTruckProfile(payload);
        setProfiles((prev) => [created, ...prev]);
      }
      resetForm();
    } catch (err) {
      const apiErr = err as ApiClientError;
      setFormError(apiErr?.message || "Failed to save truck profile.");
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async (profileId: string) => {
    setDeletingId(profileId);
    setLoadError(null);
    try {
      await deleteSavedTruckProfile(profileId);
      setProfiles((prev) => prev.filter((item) => item.id !== profileId));
      if (editingId === profileId) {
        resetForm();
      }
    } catch (err) {
      const apiErr = err as ApiClientError;
      setLoadError(apiErr?.message || "Failed to delete truck profile.");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Left: Create / Edit Form */}
        <div className="xl:col-span-5">
          <Card padding="md" className="space-y-3">
            <SectionHeader
              title={editingId ? "Edit Truck Profile" : "Add Truck Profile"}
              subtitle="Dimensions in metres, weights in kg (with live tonnes preview)."
              action={
                editingId ? (
                  <button
                    type="button"
                    onClick={resetForm}
                    className="text-xs font-semibold text-[#0284C7] hover:underline"
                  >
                    Cancel Edit
                  </button>
                ) : null
              }
            />

            {formError ? (
              <div
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-medium text-red-700"
              >
                {formError}
              </div>
            ) : null}

            <form onSubmit={(e) => void handleSubmit(e)} className="space-y-2.5">
              <div>
                <label
                  htmlFor="saved-truck-name"
                  className="mb-1 block text-xs font-semibold text-[#334155]"
                >
                  Registration ID (Number Plate / Model) *
                </label>
                <input
                  id="saved-truck-name"
                  type="text"
                  value={form.name}
                  placeholder="e.g. TN-37-BK-4421 (Volvo FH16) or TN-37-BK-4421"
                  onChange={(e) =>
                    setForm((prev) => ({ ...prev, name: e.target.value }))
                  }
                  className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="saved-truck-type"
                    className="mb-1 block text-xs font-semibold text-[#334155]"
                  >
                    Truck Type *
                  </label>
                  <select
                    id="saved-truck-type"
                    value={form.truck_type}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        truck_type: e.target.value as TruckType,
                      }))
                    }
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none"
                  >
                    {TRUCK_TYPE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="saved-truck-axles"
                    className="mb-1 block text-xs font-semibold text-[#334155]"
                  >
                    Axle Count *
                  </label>
                  <input
                    id="saved-truck-axles"
                    type="number"
                    min="2"
                    max="18"
                    value={form.axle_count}
                    onChange={(e) => updateNum("axle_count", e.target.value)}
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label
                    htmlFor="saved-truck-height"
                    className="mb-1 block text-xs font-semibold text-[#334155]"
                  >
                    Height (m) *
                  </label>
                  <input
                    id="saved-truck-height"
                    type="number"
                    step="0.1"
                    min="1"
                    max="10"
                    value={form.height_m}
                    onChange={(e) => updateNum("height_m", e.target.value)}
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="saved-truck-width"
                    className="mb-1 block text-xs font-semibold text-[#334155]"
                  >
                    Width (m) *
                  </label>
                  <input
                    id="saved-truck-width"
                    type="number"
                    step="0.1"
                    min="1"
                    max="6"
                    value={form.width_m}
                    onChange={(e) => updateNum("width_m", e.target.value)}
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="saved-truck-length"
                    className="mb-1 block text-xs font-semibold text-[#334155]"
                  >
                    Length (m) *
                  </label>
                  <input
                    id="saved-truck-length"
                    type="number"
                    step="0.1"
                    min="2"
                    max="40"
                    value={form.length_m}
                    onChange={(e) => updateNum("length_m", e.target.value)}
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="saved-truck-tare"
                    className="mb-1 block text-xs font-semibold text-[#334155]"
                  >
                    Tare Weight (kg) *
                  </label>
                  <input
                    id="saved-truck-tare"
                    type="number"
                    step="100"
                    min="500"
                    value={form.tare_weight_kg}
                    onChange={(e) => updateNum("tare_weight_kg", e.target.value)}
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="saved-truck-cap"
                    className="mb-1 block text-xs font-semibold text-[#334155]"
                  >
                    Payload Capacity (kg) *
                  </label>
                  <input
                    id="saved-truck-cap"
                    type="number"
                    step="100"
                    min="100"
                    value={form.payload_capacity_kg}
                    onChange={(e) =>
                      updateNum("payload_capacity_kg", e.target.value)
                    }
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="saved-truck-payload"
                    className="mb-1 block text-xs font-semibold text-[#334155]"
                  >
                    Actual Payload (kg)
                  </label>
                  <input
                    id="saved-truck-payload"
                    type="number"
                    step="100"
                    min="0"
                    disabled={!form.is_loaded}
                    value={form.is_loaded ? form.actual_payload_kg : 0}
                    onChange={(e) =>
                      updateNum("actual_payload_kg", e.target.value)
                    }
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none disabled:bg-slate-100 disabled:text-slate-400"
                  />
                </div>
                <div>
                  <label
                    htmlFor="saved-truck-max-axle"
                    className="mb-1 block text-xs font-semibold text-[#334155]"
                  >
                    Max Axle Load (kg, optional)
                  </label>
                  <input
                    id="saved-truck-max-axle"
                    type="number"
                    step="100"
                    min="0"
                    placeholder="Auto / Unknown"
                    value={form.max_axle_load_kg ?? ""}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        max_axle_load_kg: e.target.value
                          ? Number(e.target.value)
                          : null,
                      }))
                    }
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm text-[#101B2D] focus:border-[#36C5F0] focus:outline-none"
                  />
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2">
                <div className="flex items-center gap-3">
                  <span className="text-xs font-semibold text-[#334155]">
                    Load Status:
                  </span>
                  <label className="flex cursor-pointer items-center gap-1.5 text-xs font-medium text-[#101B2D]">
                    <input
                      type="radio"
                      name="saved-truck-load-status"
                      checked={form.is_loaded}
                      onChange={() =>
                        setForm((prev) => ({ ...prev, is_loaded: true }))
                      }
                    />
                    Loaded
                  </label>
                  <label className="flex cursor-pointer items-center gap-1.5 text-xs font-medium text-[#101B2D]">
                    <input
                      type="radio"
                      name="saved-truck-load-status"
                      checked={!form.is_loaded}
                      onChange={() =>
                        setForm((prev) => ({
                          ...prev,
                          is_loaded: false,
                          actual_payload_kg: 0,
                        }))
                      }
                    />
                    Unloaded
                  </label>
                </div>

                <div className="text-xs text-[#475569]">
                  Effective GVW:{" "}
                  <span className="font-mono font-bold text-[#101B2D]">
                    {effectiveGvwKg.toLocaleString("en-US")} kg (
                    {formatTonnes(effectiveGvwKg)})
                  </span>
                </div>
              </div>

              <Button
                type="submit"
                variant="secondary"
                size="md"
                className="w-full"
                disabled={isSaving}
                leftIcon={
                  isSaving ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : editingId ? (
                    <Save className="h-4 w-4" />
                  ) : (
                    <Plus className="h-4 w-4" />
                  )
                }
              >
                {isSaving
                  ? "Saving..."
                  : editingId
                    ? "Update Truck Profile"
                    : "Save Truck Profile"}
              </Button>
            </form>
          </Card>
        </div>

        {/* Right: Saved Truck Profiles List */}
        <div className="space-y-4 xl:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-lg font-bold text-[#101B2D]">
              Saved Truck Profiles
            </h2>
            <span className="text-xs font-medium text-[#64748B]">
              Stored persistently in SQLite database
            </span>
          </div>

          {loadError ? (
            <ErrorState
              title="Unable to Load Truck Profiles"
              message={loadError}
              onRetry={() => {
                void fetchProfiles();
              }}
            />
          ) : null}

          {isLoading ? (
            <Card padding="lg" className="flex items-center gap-3 text-sm text-[#475569]">
              <Loader2 className="h-4 w-4 animate-spin text-[#36C5F0]" />
              Loading saved truck profiles...
            </Card>
          ) : profiles.length === 0 ? (
            <Card padding="lg" className="text-center">
              <Truck className="mx-auto h-8 w-8 text-[#94A3B8]" />
              <p className="mt-2 text-sm font-semibold text-[#101B2D]">
                No saved truck profiles yet
              </p>
              <p className="mt-1 text-xs text-[#64748B]">
                Create a truck profile on the left to reuse it quickly when
                planning journeys.
              </p>
            </Card>
          ) : (
            <div className="space-y-3">
              {profiles.map((tp) => (
                <Card key={tp.id} padding="md" className="space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-bold text-[#101B2D]">
                          {tp.name}
                        </h3>
                        <StatusBadge
                          label={tp.is_loaded ? "Loaded" : "Unloaded"}
                          tone={tp.is_loaded ? "success" : "neutral"}
                        />
                      </div>
                      <p className="mt-0.5 text-xs text-[#475569]">
                        {getTruckTypeLabel(tp.truck_type)} ·{" "}
                        {tp.axle_count ?? "—"}-Axle
                      </p>
                    </div>

                    <div className="flex items-center gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleEdit(tp)}
                        leftIcon={<Edit3 className="h-3.5 w-3.5" />}
                      >
                        Edit
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={deletingId === tp.id}
                        onClick={() => {
                          void handleDelete(tp.id);
                        }}
                        leftIcon={
                          deletingId === tp.id ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <Trash2 className="h-3.5 w-3.5 text-red-600" />
                          )
                        }
                      >
                        Delete
                      </Button>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2 text-xs">
                    <span className="rounded-md bg-[#F1F5F9] px-2.5 py-1 font-mono font-medium text-[#1E293B]">
                      H: {tp.height_m ?? "—"} m
                    </span>
                    <span className="rounded-md bg-[#F1F5F9] px-2.5 py-1 font-mono font-medium text-[#1E293B]">
                      W: {tp.width_m ?? "—"} m
                    </span>
                    <span className="rounded-md bg-[#F1F5F9] px-2.5 py-1 font-mono font-medium text-[#1E293B]">
                      L: {tp.length_m ?? "—"} m
                    </span>
                    <span className="rounded-md bg-[#F1F5F9] px-2.5 py-1 font-mono font-medium text-[#1E293B]">
                      GVW: {formatTonnes(tp.effective_gvw_kg)} (
                      {tp.effective_gvw_kg.toLocaleString("en-US")} kg)
                    </span>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
