export type HealthResponse = {
  status: "ok"
  service: string
  version: string
}

export type ReadinessResponse = {
  status: "ready" | "unavailable"
  database: "connected" | "disconnected"
}

export type ApiErrorCode =
  | "http_error"
  | "timeout"
  | "unavailable"
  | "invalid_response"
  | "invalid_base_url"
  | "unauthenticated"
  | "auth_unavailable"
  | "validation_error"
  | "integrity_rejected"
  | "conflict"
  | "not_found"
  | "database_unavailable"
  | "rate_limited"
