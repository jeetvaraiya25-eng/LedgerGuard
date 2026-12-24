import { type NextRequest, NextResponse } from "next/server"

import { safeNextPath } from "@/lib/auth/validation"
import { createRouteSupabase } from "@/lib/supabase/route-client"

const accessTokenLimit = 8192
const refreshTokenLimit = 4096

function redirectToLogin(request: NextRequest, code: "verify" | "configuration" | "session") {
  return NextResponse.redirect(new URL(`/login?error=${code}`, request.url), 303)
}

export async function POST(request: NextRequest) {
  const origin = request.headers.get("origin")
  if (origin !== request.nextUrl.origin) {
    return redirectToLogin(request, "verify")
  }
  const form = await request.formData().catch(() => null)
  if (!form) return redirectToLogin(request, "session")
  const accessToken = form.get("access_token")
  const refreshToken = form.get("refresh_token")
  const nextValue = form.get("next")
  if (
    typeof accessToken !== "string" ||
    typeof refreshToken !== "string" ||
    accessToken.length === 0 ||
    refreshToken.length === 0 ||
    accessToken.length > accessTokenLimit ||
    refreshToken.length > refreshTokenLimit
  ) {
    return redirectToLogin(request, "session")
  }
  const nextPath = safeNextPath(typeof nextValue === "string" ? nextValue : null)
  const success = NextResponse.redirect(new URL(nextPath, request.url), 303)
  const supabase = createRouteSupabase(request, success)
  if (!supabase) {
    return redirectToLogin(request, "configuration")
  }
  try {
    const { data, error } = await supabase.auth.setSession({
      access_token: accessToken,
      refresh_token: refreshToken,
    })
    if (error || !data.session) {
      return redirectToLogin(request, "verify")
    }
  } catch {
    return redirectToLogin(request, "verify")
  }
  success.cookies.set("lg-auth-check", "1", {
    path: "/",
    sameSite: "lax",
    secure: request.nextUrl.protocol === "https:",
    httpOnly: false,
    maxAge: 120,
  })
  success.cookies.set("lg-welcome", "signed-in", { path: "/app", maxAge: 60, sameSite: "lax" })
  return success
}
