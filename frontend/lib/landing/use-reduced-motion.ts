"use client"

import { useSyncExternalStore } from "react"

const QUERY = "(prefers-reduced-motion: reduce)"

function subscribe(onChange: () => void) {
  const media = window.matchMedia(QUERY)
  media.addEventListener("change", onChange)
  return () => media.removeEventListener("change", onChange)
}

/**
 * Whether the visitor asked for reduced motion. The server render and hydration always see
 * `false`, so the markup matches; React then re-renders with the real preference. Use it for
 * layout decisions (pinning, scroll scale). Motion's own `reducedMotion="user"` setting handles
 * entrance transitions.
 */
export function usePrefersReducedMotion() {
  return useSyncExternalStore(
    subscribe,
    () => window.matchMedia(QUERY).matches,
    () => false,
  )
}
