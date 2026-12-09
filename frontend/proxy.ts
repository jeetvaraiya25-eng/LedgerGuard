import { createServerClient } from "@supabase/ssr"
import { type NextRequest, NextResponse } from "next/server"

import { safeNextPath } from "@/lib/auth/validation"
import { supabaseEnv } from "@/lib/supabase/env"

const protectedPrefix = "/account"

export async function proxy(request: NextRequest) {
  const env = supabaseEnv()
  if (!env) {
    if (request.nextUrl.pathname.startsWith(protectedPrefix)) {
      return NextResponse.redirect(new URL("/login?error=configuration", request.url))
    }
    return NextResponse.next()
  }

  let response = NextResponse.next({ request })
  const supabase = createServerClient(env.url, env.key, {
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
  const path = request.nextUrl.pathname
  if (path.startsWith(protectedPrefix) && !signedIn) {
    const login = new URL("/login", request.url)
    login.searchParams.set("next", safeNextPath(path))
    const hasAuthCookie = request.cookies.getAll().some((cookie) => cookie.name.includes("auth-token"))
    if (hasAuthCookie) {
      login.searchParams.set("error", "session")
    }
    return NextResponse.redirect(login)
  }
  if (signedIn && (path === "/login" || path === "/signup")) {
    return NextResponse.redirect(new URL(safeNextPath(request.nextUrl.searchParams.get("next")), request.url))
  }
  return response
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)"],
}
