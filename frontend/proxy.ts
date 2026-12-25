import { createServerClient } from "@supabase/ssr"
import { type NextRequest, NextResponse } from "next/server"

import { safeNextPath } from "@/lib/auth/validation"
import { supabaseEnv } from "@/lib/supabase/env"

const protectedPrefixes = ["/account", "/app"]
const attemptCookie = "lg-auth-check"

function redirectKeepingCookies(url: URL, source: NextResponse) {
  const redirect = NextResponse.redirect(url)
  for (const cookie of source.cookies.getAll()) {
    redirect.cookies.set(cookie)
  }
  return redirect
}

function clearAttemptCookie(response: NextResponse) {
  response.cookies.set(attemptCookie, "", { path: "/", maxAge: 0 })
}

export async function proxy(request: NextRequest) {
  // The public landing page has no session-dependent content.
  if (request.nextUrl.pathname === "/") return NextResponse.next()
  const env = supabaseEnv()
  if (!env) {
    if (protectedPrefixes.some((prefix) => request.nextUrl.pathname.startsWith(prefix))) {
      return NextResponse.redirect(new URL("/login?error=configuration", request.url))
    }
    return NextResponse.next()
  }

  const path = request.nextUrl.pathname
  const protectedPath = protectedPrefixes.some((prefix) => path.startsWith(prefix))
  const hasAuthCookie = request.cookies.getAll().some((cookie) => cookie.name.includes("auth-token"))
  // Unsigned public routes do not need a provider lookup. Protected routes and
  // /login still verify the session on every request.
  if (!protectedPath && path !== "/login" && !hasAuthCookie) {
    const response = NextResponse.next()
    if (request.cookies.get(attemptCookie)) {
      clearAttemptCookie(response)
    }
    return response
  }

  let response = NextResponse.next({ request })
  const supabase = createServerClient(env.url, env.key, {
    cookieOptions: { secure: request.nextUrl.protocol === "https:", sameSite: "lax" },
    cookies: {
      getAll() {
        return request.cookies.getAll()
      },
      setAll(cookiesToSet) {
        for (const { name, value } of cookiesToSet) {
          request.cookies.set(name, value)
        }
        response = NextResponse.next({ request })
        for (const { name, value, options } of cookiesToSet) {
          response.cookies.set(name, value, options)
        }
      },
    },
  })

  const { data } = await supabase.auth.getUser()
  const signedIn = Boolean(data.user)
  if (request.cookies.get(attemptCookie)) {
    clearAttemptCookie(response)
  }
  if (protectedPath && !signedIn) {
    const login = new URL("/login", request.url)
    login.searchParams.set("next", path === "/account" ? path : safeNextPath(path))
    const hasAuthCookie = request.cookies.getAll().some((cookie) => cookie.name.includes("auth-token"))
    const sawAttempt = request.cookies.get(attemptCookie)?.value === "1"
    if (hasAuthCookie) {
      login.searchParams.set("error", "verify")
    } else if (sawAttempt) {
      login.searchParams.set("error", "session")
    }
    const redirect = redirectKeepingCookies(login, response)
    clearAttemptCookie(redirect)
    return redirect
  }
  if (signedIn && path === "/login") {
    const redirect = redirectKeepingCookies(
      new URL(safeNextPath(request.nextUrl.searchParams.get("next")), request.url),
      response,
    )
    clearAttemptCookie(redirect)
    return redirect
  }
  return response
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)"],
}
