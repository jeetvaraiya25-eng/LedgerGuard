import { type NextRequest, NextResponse } from "next/server"
import type { EmailOtpType } from "@supabase/supabase-js"

import { confirmationRedirectCode } from "@/lib/auth/messages"
import { createRouteSupabase } from "@/lib/supabase/route-client"

const otpTypes = new Set<EmailOtpType>(["signup", "invite", "magiclink", "recovery", "email_change", "email"])

export async function GET(request: NextRequest) {
  try {
    return await confirm(request)
  } catch {
    return NextResponse.redirect(new URL("/login?error=verify", request.url))
  }
}

async function confirm(request: NextRequest) {
  const url = new URL(request.url)
  if (url.searchParams.get("type") === "recovery") {
    url.pathname = "/reset-password"
    return NextResponse.redirect(url)
  }
  if (url.searchParams.get("error") || url.searchParams.get("error_code")) {
    const reason = confirmationRedirectCode(url.searchParams.get("error_code"), null)
    return NextResponse.redirect(new URL(`/login?error=${reason}`, url.origin))
  }
  const response = NextResponse.redirect(new URL("/app", url.origin))
  // Presentation only. Error redirects discard this response.
  response.cookies.set("lg-welcome", url.searchParams.get("type") === "signup" ? "created" : "confirmed",
    { path: "/app", maxAge: 60, sameSite: "lax" })
  const supabase = createRouteSupabase(request, response)
  if (!supabase) {
    return NextResponse.redirect(new URL("/login?error=configuration", url.origin))
  }
  const code = url.searchParams.get("code")
  const tokenHash = url.searchParams.get("token_hash")
  const type = url.searchParams.get("type")
  if (code) {
    const { data, error } = await supabase.auth.exchangeCodeForSession(code)
    if (error) {
      const reason = confirmationRedirectCode(error.code, error.message)
      return NextResponse.redirect(new URL(`/login?error=${reason}`, url.origin))
    }
    if (!data.session) return NextResponse.redirect(new URL("/login?error=verify", url.origin))
    return response
  }
  if (tokenHash && type && otpTypes.has(type as EmailOtpType)) {
    const { data, error } = await supabase.auth.verifyOtp({
      token_hash: tokenHash,
      type: type as EmailOtpType,
    })
    if (error) {
      const reason = confirmationRedirectCode(error.code, error.message)
      return NextResponse.redirect(new URL(`/login?error=${reason}`, url.origin))
    }
    if (!data.session) return NextResponse.redirect(new URL("/login?error=verify", url.origin))
    return response
  }
  return NextResponse.redirect(new URL("/login?error=missing", url.origin))
}
