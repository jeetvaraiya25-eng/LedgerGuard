"use client"

import { createBrowserClient } from "@supabase/ssr"

import { supabaseEnv } from "@/lib/supabase/env"

export function createBrowserSupabase() {
  const env = supabaseEnv()
  if (!env) {
    return null
  }
  return createBrowserClient(env.url, env.key, {
    cookieOptions: { secure: typeof window !== "undefined" && window.location.protocol === "https:", sameSite: "lax" },
    auth: {
      flowType: "pkce",
      detectSessionInUrl: false,
      persistSession: true,
      autoRefreshToken: true,
    },
  })
}
