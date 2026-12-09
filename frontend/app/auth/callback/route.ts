import { type NextRequest, NextResponse } from "next/server"

import { safeNextPath } from "@/lib/auth/validation"
import { createRouteSupabase } from "@/lib/supabase/route-client"

export async function GET(request: NextRequest) {
  const url = new URL(request.url)
  const error = url.searchParams.get("error")
  if (error) {
    const code = error === "access_denied" ? "cancelled" : "provider"
    return NextResponse.redirect(new URL(`/login?error=${code}`, url.origin))
  }
  const code = url.searchParams.get("code")
  const nextPath = safeNextPath(url.searchParams.get("next"))
  if (!code) {
    return NextResponse.redirect(new URL("/login?error=missing", url.origin))
  }
  const response = NextResponse.redirect(new URL(nextPath, url.origin))
  const supabase = createRouteSupabase(request, response)
  if (!supabase) {
    return NextResponse.redirect(new URL("/login?error=configuration", url.origin))
  }
  const { error: exchangeError } = await supabase.auth.exchangeCodeForSession(code)
  if (exchangeError) {
    return NextResponse.redirect(new URL("/login?error=expired", url.origin))
  }
  return response
}
