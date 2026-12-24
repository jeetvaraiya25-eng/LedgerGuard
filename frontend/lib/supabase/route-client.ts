import { createServerClient } from "@supabase/ssr"
import { type NextRequest, NextResponse } from "next/server"

import { supabaseEnv } from "@/lib/supabase/env"

export function createRouteSupabase(request: NextRequest, response: NextResponse) {
  const env = supabaseEnv()
  if (!env) {
    return null
  }
  return createServerClient(env.url, env.key, {
    cookieOptions: { secure: request.nextUrl.protocol === "https:", sameSite: "lax" },
    cookies: {
      getAll() {
        return request.cookies.getAll()
      },
      setAll(cookiesToSet) {
        for (const { name, value, options } of cookiesToSet) {
          response.cookies.set(name, value, options)
        }
      },
    },
  })
}
