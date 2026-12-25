import type { ApiErrorCode, HealthResponse, ReadinessResponse } from "@/types/api"

const DEFAULT_TIMEOUT_MS = 20_000
// A sleeping free-tier API can take about a minute to wake. GETs keep retrying for that long.
const COLD_START_BUDGET_MS = 60_000
const COLD_START_MAX_PAUSE_MS = 8_000
const DEFAULT_BASE_URL = "http://localhost:8000"

export class ApiError extends Error {
  readonly status: number | null
  readonly code: ApiErrorCode

  constructor(message: string, status: number | null, code: ApiErrorCode) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.code = code
  }
}

export function resolveApiBaseUrl(value: string | undefined = process.env.NEXT_PUBLIC_API_BASE_URL): string {
  const trimmed = value?.trim()
  const candidate = trimmed && trimmed.length > 0 ? trimmed : DEFAULT_BASE_URL
  let parsed: URL
  try {
    parsed = new URL(candidate)
  } catch {
    throw new ApiError("The API base URL is not a valid http(s) URL.", null, "invalid_base_url")
  }
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new ApiError("The API base URL must use http or https.", null, "invalid_base_url")
  }
  if (parsed.username || parsed.password) {
    throw new ApiError("The API base URL must not include credentials.", null, "invalid_base_url")
  }
  return candidate.replace(/\/$/, "")
}

type RequestOptions = {
  method?: "GET" | "POST" | "PUT"
  body?: unknown
  timeoutMs?: number
  accessToken?: string
  signal?: AbortSignal
  acceptedStatuses?: number[]
}

async function requestJson(path: string, options: RequestOptions = {}): Promise<unknown> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), options.timeoutMs ?? DEFAULT_TIMEOUT_MS)
  const abortFromCaller = () => controller.abort()
  options.signal?.addEventListener("abort", abortFromCaller)
  const headers: Record<string, string> = { Accept: "application/json" }
  if (options.accessToken) {
    headers.Authorization = `Bearer ${options.accessToken}`
  }
  try {
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json"
    }
    const response = await fetch(`${resolveApiBaseUrl()}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: controller.signal,
      cache: "no-store",
    })
    const accepted = new Set([200, ...(options.acceptedStatuses ?? [])])
    if (!accepted.has(response.status)) {
      throw new ApiError("The LedgerGuard API did not accept the request.", response.status, "http_error")
    }
    try {
      return await response.json()
    } catch {
      throw new ApiError("The LedgerGuard API returned an unreadable response.", response.status, "invalid_response")
    }
  } catch (error) {
    if (error instanceof ApiError) {
      throw error
    }
    if (error instanceof Error && error.name === "AbortError") {
      throw new ApiError("The LedgerGuard API did not respond in time.", null, "timeout")
    }
    throw new ApiError("The LedgerGuard API is unavailable.", null, "unavailable")
  } finally {
    clearTimeout(timeout)
    options.signal?.removeEventListener("abort", abortFromCaller)
  }
}

function readHealth(value: unknown): HealthResponse {
  if (!value || typeof value !== "object") {
    throw new ApiError("The health response was not recognized.", null, "invalid_response")
  }
  const record = value as Record<string, unknown>
  if (record.status !== "ok" || typeof record.service !== "string" || typeof record.version !== "string") {
    throw new ApiError("The health response was not recognized.", null, "invalid_response")
  }
  return { status: "ok", service: record.service, version: record.version }
}

function readReadiness(value: unknown): ReadinessResponse {
  if (!value || typeof value !== "object") {
    throw new ApiError("The readiness response was not recognized.", null, "invalid_response")
  }
  const record = value as Record<string, unknown>
  const ready = record.status === "ready" && record.database === "connected"
  const unavailable = record.status === "unavailable" && record.database === "disconnected"
  if (!ready && !unavailable) {
    throw new ApiError("The readiness response was not recognized.", null, "invalid_response")
  }
  return ready
    ? { status: "ready", database: "connected" }
    : { status: "unavailable", database: "disconnected" }
}

const KNOWN_CODES = new Set<ApiErrorCode>([
  "http_error",
  "timeout",
  "unavailable",
  "invalid_response",
  "invalid_base_url",
  "unauthenticated",
  "auth_unavailable",
  "validation_error",
  "integrity_rejected",
  "conflict",
  "not_found",
  "database_unavailable",
  "rate_limited",
])

export type ApiFailure = {
  status: number
  code: ApiErrorCode
  message: string
  detail: unknown
}

function coldStartFailure(error: unknown): boolean {
  return error instanceof ApiError && (error.code === "timeout" || error.code === "unavailable" || error.code === "database_unavailable")
}

function pause(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

export async function apiRequest(path: string, options: RequestOptions = {}): Promise<unknown> {
  const method = options.method ?? "GET"
  if (method !== "GET") {
    return apiRequestOnce(path, options)
  }
  const started = Date.now()
  for (let attempt = 0; ; attempt += 1) {
    try {
      return await apiRequestOnce(path, options)
    } catch (error) {
      const wait = Math.min(1000 * 2 ** attempt, COLD_START_MAX_PAUSE_MS)
      if (!coldStartFailure(error) || options.signal?.aborted || Date.now() - started + wait > COLD_START_BUDGET_MS) {
        throw error
      }
      await pause(wait)
    }
  }
}

async function apiRequestOnce(path: string, options: RequestOptions = {}): Promise<unknown> {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), options.timeoutMs ?? DEFAULT_TIMEOUT_MS)
  const abortFromCaller = () => controller.abort()
  options.signal?.addEventListener("abort", abortFromCaller)
  const headers: Record<string, string> = { Accept: "application/json" }
  if (options.accessToken) {
    headers.Authorization = `Bearer ${options.accessToken}`
  }
  try {
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json"
    }
    const response = await fetch(`${resolveApiBaseUrl()}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: controller.signal,
      cache: "no-store",
    })
    const payload = await response.json().catch(() => null)
    if (!response.ok) {
      const record = payload && typeof payload === "object" ? (payload as Record<string, unknown>) : {}
      const code = typeof record.code === "string" && KNOWN_CODES.has(record.code as ApiErrorCode)
        ? (record.code as ApiErrorCode)
        : response.status === 401
          ? "unauthenticated"
          : response.status === 404
            ? "not_found"
            : response.status === 409
              ? "conflict"
              : response.status === 422
                ? "validation_error"
                : response.status === 429
                  ? "rate_limited"
                  : response.status === 503
                    ? "database_unavailable"
                    : response.status === 502 || response.status === 504
                      ? "unavailable"
                      : "http_error"
      const message = typeof record.message === "string" && record.message.length < 240
        ? record.message
        : "The LedgerGuard API did not accept the request."
      const retry = Number(response.headers?.get("Retry-After"))
      if (response.status === 429 && retry > 0) {
        throw new ApiError(message + " Try again in " + Math.ceil(retry / 60) + " min.", 429, code)
      }
      if (response.status === 503) {
        throw new ApiError("Service temporarily unavailable. Please try again shortly.", 503, code)
      }
      if (response.status === 502 || response.status === 504) {
        throw new ApiError("The LedgerGuard API is starting. Please try again shortly.", response.status, "unavailable")
      }
      throw new ApiError(message, response.status, code)
    }
    return payload
  } catch (error) {
    if (error instanceof ApiError) {
      throw error
    }
    if (error instanceof Error && error.name === "AbortError") {
      throw new ApiError("The LedgerGuard API did not respond in time.", null, "timeout")
    }
    throw new ApiError("The LedgerGuard API is unavailable.", null, "unavailable")
  } finally {
    clearTimeout(timeout)
    options.signal?.removeEventListener("abort", abortFromCaller)
  }
}

export function getHealth(options?: RequestOptions): Promise<HealthResponse> {
  return requestJson("/health", options).then(readHealth)
}

export function getReadiness(options?: RequestOptions): Promise<ReadinessResponse> {
  return requestJson("/health/ready", { ...options, acceptedStatuses: [503] }).then(readReadiness)
}
