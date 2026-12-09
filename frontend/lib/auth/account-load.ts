import type { ApiErrorCode } from "../../types/api"

export function accountRequestError(status: number): { message: string; code: ApiErrorCode } | null {
  if (status === 401) {
    return { message: "Sign in is required.", code: "unauthenticated" }
  }
  if (status === 503) {
    return { message: "Sign-in could not be verified.", code: "auth_unavailable" }
  }
  if (status === 404 || (status >= 200 && status < 300)) {
    return null
  }
  return {
    message: "The LedgerGuard API did not accept the request.",
    code: "http_error",
  }
}

export function showEmptyWorkspaces(loaded: boolean, count: number): boolean {
  return loaded && count === 0
}
