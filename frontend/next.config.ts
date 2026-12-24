import type { NextConfig } from "next";

// Public variables are embedded at build time. Never ship local fallbacks on Vercel.
if (process.env.VERCEL_ENV === "production" || process.env.VERCEL_ENV === "preview") {
  for (const name of ["NEXT_PUBLIC_API_BASE_URL", "NEXT_PUBLIC_SUPABASE_URL"]) {
    const value = process.env[name]?.trim()
    const url = value && URL.canParse(value) ? new URL(value) : null
    if (!url || url.protocol !== "https:" || ![url.origin, url.origin + "/"].includes(value ?? "") ||
        /(^|\.)localhost$|^127\.|^0\.|^\[/.test(url.hostname)) {
      throw new Error(`${name} requires a public HTTPS origin`)
    }
  }
  if (!process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY?.trim().startsWith("sb_publishable_")) {
    throw new Error("Configure a Supabase publishable key before building")
  }
}

const nextConfig: NextConfig = {
  // Auth links can carry single-use codes in the query string.
  logging: { incomingRequests: false },
  devIndicators: false,
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
