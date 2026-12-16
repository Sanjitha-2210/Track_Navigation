import "@testing-library/jest-dom/vitest";
import { vi } from "vitest";

class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}

globalThis.ResizeObserver = MockResizeObserver;

vi.mock("maplibre-gl", () => {
  const Map = vi.fn(() => ({
    addControl: vi.fn(),
    fitBounds: vi.fn(),
    flyTo: vi.fn(),
    resize: vi.fn(),
    remove: vi.fn(),
    isStyleLoaded: vi.fn(() => true),
    once: vi.fn(),
    getLayer: vi.fn(() => undefined),
    getSource: vi.fn(() => undefined),
    addSource: vi.fn(),
    addLayer: vi.fn(),
    removeLayer: vi.fn(),
    removeSource: vi.fn(),
  }));
  const Marker = vi.fn(() => ({
    setLngLat: vi.fn().mockReturnThis(),
    setPopup: vi.fn().mockReturnThis(),
    addTo: vi.fn().mockReturnThis(),
    remove: vi.fn(),
  }));
  const Popup = vi.fn(() => ({
    setText: vi.fn().mockReturnThis(),
  }));
  const LngLatBounds = vi.fn(() => ({
    extend: vi.fn(),
  }));
  const NavigationControl = vi.fn();

  return {
    default: {
      Map,
      Marker,
      Popup,
      LngLatBounds,
      NavigationControl,
    },
    Map,
    Marker,
    Popup,
    LngLatBounds,
    NavigationControl,
  };
});
