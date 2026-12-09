import { type NextRequest, NextResponse } from "next/server"
import type { EmailOtpType } from "@supabase/supabase-js"

import { createRouteSupabase } from "@/lib/supabase/route-client"

const otpTypes = new Set<EmailOtpType>(["signup", "invite", "magiclink", "recovery", "email_change", "email"])

export async function GET(request: NextRequest) {
  const url = new URL(request.url)
  if (url.searchParams.get("error")) {
    return NextResponse.redirect(new URL("/login?error=expired", url.origin))
  }
  const response = NextResponse.redirect(new URL("/account", url.origin))
  const supabase = createRouteSupabase(request, response)
  if (!supabase) {
    return NextResponse.redirect(new URL("/login?error=configuration", url.origin))
  }
  const code = url.searchParams.get("code")
  const tokenHash = url.searchParams.get("token_hash")
  const type = url.searchParams.get("type")
  if (code) {
    const { error } = await supabase.auth.exchangeCodeForSession(code)
    if (error) {
      return NextResponse.redirect(new URL("/login?error=expired", url.origin))
    }
    return response
  }
  if (tokenHash && type && otpTypes.has(type as EmailOtpType)) {
    const { error } = await supabase.auth.verifyOtp({
      token_hash: tokenHash,
      type: type as EmailOtpType,
    })
    if (error) {
      return NextResponse.redirect(new URL("/login?error=expired", url.origin))
    }
    return response
  }
  return NextResponse.redirect(new URL("/login?error=missing", url.origin))
}
