import axios, { AxiosError, AxiosInstance } from "axios";
import type { ApiClientError, ApiErrorDetail } from "../types/api";

const DEFAULT_BASE_URL = "http://127.0.0.1:8000/api/v1";
const DEFAULT_TIMEOUT_MS = 5000;

const baseURL =
  import.meta.env.VITE_API_BASE_URL?.trim() || DEFAULT_BASE_URL;

const parsedTimeout = Number(import.meta.env.VITE_API_TIMEOUT_MS);
const timeout =
  Number.isFinite(parsedTimeout) && parsedTimeout > 0
    ? parsedTimeout
    : DEFAULT_TIMEOUT_MS;

export const apiClient: AxiosInstance = axios.create({
  baseURL,
  timeout,
  headers: {
    Accept: "application/json",
    "Content-Type": "application/json",
  },
});

export function normalizeApiError(error: unknown): ApiClientError {
  if (axios.isCancel(error)) {
    return {
      kind: "cancelled",
      message: "Request was cancelled.",
    };
  }

  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ error?: ApiErrorDetail }>;

    if (axiosError.code === "ERR_CANCELED") {
      return {
        kind: "cancelled",
        message: "Request was cancelled.",
      };
    }

    if (axiosError.code === "ECONNABORTED") {
      return {
        kind: "timeout",
        message: "Backend request timed out. Please verify the API server is responsive.",
      };
    }

    if (!axiosError.response) {
      return {
        kind: "network",
        message: "Unable to reach the RouteWise AI backend service.",
      };
    }

    const status = axiosError.response.status;
    const serverDetail = axiosError.response.data?.error;

    return {
      kind: "server",
      status,
      detail: serverDetail,
      message:
        serverDetail?.message ||
        `Backend responded with HTTP ${status}.`,
    };
  }

  return {
    kind: "unknown",
    message: "An unexpected error occurred while communicating with the API.",
  };
}
