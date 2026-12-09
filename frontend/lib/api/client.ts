import type { ApiErrorCode, HealthResponse, ReadinessResponse } from "@/types/api"

const DEFAULT_TIMEOUT_MS = 8_000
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

export function getHealth(options?: RequestOptions): Promise<HealthResponse> {
  return requestJson("/health", options).then(readHealth)
}

export function getReadiness(options?: RequestOptions): Promise<ReadinessResponse> {
  return requestJson("/health/ready", { ...options, acceptedStatuses: [503] }).then(readReadiness)
}
