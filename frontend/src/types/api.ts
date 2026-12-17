export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export type BackendConnectionState = "checking" | "connected" | "unavailable";

export interface ApiErrorDetail {
  code: string;
  message: string;
  status: number;
  fields?: Record<string, unknown>;
}

export interface ApiClientError {
  kind: "network" | "timeout" | "server" | "cancelled" | "unknown";
  message: string;
  status?: number;
  detail?: ApiErrorDetail;
}
