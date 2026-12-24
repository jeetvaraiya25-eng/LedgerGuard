export const MIN_PASSWORD_LENGTH = 12
export const MAX_PASSWORD_LENGTH = 128

export function emailError(email: string): string | null {
  const value = email.trim()
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
    return "Enter a valid email address."
  }
  return null
}

export function passwordError(password: string): string | null {
  if (password.length < MIN_PASSWORD_LENGTH) {
    return `Use at least ${MIN_PASSWORD_LENGTH} characters.`
  }
  if (password.length > MAX_PASSWORD_LENGTH) {
    return `Use at most ${MAX_PASSWORD_LENGTH} characters.`
  }
  return null
}

export function passwordConfirmationError(password: string, confirmation: string): string | null {
  if (confirmation.length === 0 || password !== confirmation) {
    return "Those passwords do not match."
  }
  return null
}

export function safeNextPath(value: string | null | undefined): string {
  // Only application destinations. Never forward auth codes or nested redirects.
  if (value && /^\/app(?:\/(?:new|agents|reviews|resilience|benchmarks|audit|settings|runs(?:\/[a-zA-Z0-9_-]+)?))?$/.test(value)) return value
  return "/app"
}

export function authFailureMessage(raw: string | undefined, fallback: string): string {
  const message = raw?.trim() ?? ""
  if (!message || message.length > 180 || /bearer|eyj|refresh_token|access_token/i.test(message)) {
    return fallback
  }
  if (/invalid login credentials/i.test(message)) {
    return "That email or password is not correct."
  }
  if (/email not confirmed/i.test(message)) {
    return "Confirm your email before signing in."
  }
  if (/already registered|already been registered/i.test(message)) {
    return fallback
  }
  if (/password/i.test(message) && /least|short|characters/i.test(message)) {
    return `Use at least ${MIN_PASSWORD_LENGTH} characters.`
  }
  return fallback
}
