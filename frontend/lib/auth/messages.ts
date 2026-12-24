export type AuthLinkCode =
  | "expired"
  | "consumed"
  | "verifier"
  | "missing"
  | "cancelled"
  | "provider"
  | "configuration"
  | "session"
  | "verify"

const linkMessages: Record<AuthLinkCode, string> = {
  expired: "That link is invalid or has expired. Request a new one and open it in this browser.",
  consumed:
    "This link has expired or was already used. Request a new link and open it in this browser.",
  verifier:
    "That link has to be opened in the browser that requested it. Request a new message from this browser.",
  missing: "That link was incomplete. Request a new one.",
  cancelled: "The provider sign-in was cancelled.",
  provider: "The provider could not complete sign-in.",
  configuration: "Supabase is not configured for this frontend.",
  session: "Sign-in did not keep a session in this browser. Allow cookies for this site and try again.",
  verify: "Sign-in could not be verified. Try again.",
}

export function linkFailureMessage(code: string | null | undefined): string | null {
  if (!code || !Object.hasOwn(linkMessages, code)) {
    return null
  }
  return linkMessages[code as AuthLinkCode]
}

export function confirmationRedirectCode(errorCode: string | null | undefined, message: string | null | undefined): "consumed" | "verifier" | "expired" {
  const code = errorCode?.toLowerCase() ?? ""
  const text = message?.toLowerCase() ?? ""
  if (code === "otp_expired" || text.includes("code verifier") || text.includes("pkce") || text.includes("flow state")) {
    return text.includes("code verifier") || text.includes("pkce") || text.includes("flow state") ? "verifier" : "consumed"
  }
  if (text.includes("code verifier") || text.includes("pkce") || text.includes("flow state")) {
    return "verifier"
  }
  if (code.includes("expired") || text.includes("expired") || text.includes("already")) {
    return "consumed"
  }
  return "expired"
}

export function rateLimitSeconds(message: string | undefined): number | null {
  if (!message) {
    return null
  }
  const match = /after (\d+) second/i.exec(message)
  if (match) {
    return Number(match[1])
  }
  if (/rate limit|too many|security purposes|only request this/i.test(message)) {
    return 60
  }
  return null
}

export const confirmationNotice = "Check your email and open the confirmation link if one arrives. Already confirmed? Sign in instead."

export function accountStatusHidden(error: { code?: string; message?: string }) {
  return ["email_exists", "user_already_exists", "user_not_found", "email_not_found"].includes(error.code ?? "") ||
    /already (been )?(confirmed|registered)|email address already|user not found/i.test(error.message ?? "")
}

export function isUnconfirmed(code: string | undefined, message: string | undefined): boolean {
  return code === "email_not_confirmed" || /email not confirmed/i.test(message ?? "")
}

export function signInFeedback(
  error: { code?: string; message?: string } | null,
  hasSession: boolean,
): { message: string; offerResend: boolean } | null {
  if (!error && hasSession) {
    return null
  }
  if (isUnconfirmed(error?.code, error?.message)) {
    return {
      message: "Confirm your email before signing in. You can send another confirmation message below.",
      offerResend: true,
    }
  }
  const wait = rateLimitSeconds(error?.message)
  if (wait !== null) {
    return {
      message: `Wait ${wait} seconds before trying again. No message was sent.`,
      offerResend: false,
    }
  }
  if (error && /invalid login credentials|invalid credentials/i.test(error.message ?? "")) {
    return { message: "That email or password is not correct.", offerResend: false }
  }
  if (!hasSession) {
    return {
      message: "Sign-in did not start a session. Confirm your email, then try again.",
      offerResend: true,
    }
  }
  return { message: "Sign-in could not be completed.", offerResend: false }
}

export function resendFeedback(error: { code?: string; message?: string } | null): {
  sent: boolean
  message: string
  waitSeconds: number | null
} {
  if (!error || accountStatusHidden(error)) {
    return {
      sent: true,
      message: confirmationNotice,
      waitSeconds: 60,
    }
  }
  const wait = rateLimitSeconds(error.message)
  if (wait !== null) {
    return {
      sent: false,
      message: `Wait ${wait} seconds before requesting another confirmation email. No message was sent.`,
      waitSeconds: wait,
    }
  }
  return {
    sent: false,
    message: "The confirmation email could not be sent.",
    waitSeconds: null,
  }
}
