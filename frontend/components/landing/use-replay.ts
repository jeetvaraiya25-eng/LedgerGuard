"use client"

import { useInView } from "motion/react"
import { useEffect, useRef, useState } from "react"
import { usePrefersReducedMotion } from "@/lib/landing/use-reduced-motion"

/** One clock per visible replay. Scrubbing stops the clock and preserves the chosen event. */
export function useReplay(lengths: number[], interval: number) {
  const ref = useRef<HTMLDivElement>(null)
  const visible = useInView(ref, { amount: 0.1 })
  const reduced = usePrefersReducedMotion()
  const [position, setPosition] = useState({ item: 0, step: 0, paused: false, cycle: false })
  const { item, step, paused, cycle } = position
  const last = lengths[item] - 1
  const end = reduced || step === last
  const count = lengths.length

  useEffect(() => {
    if (!visible || paused || reduced || (end && !cycle)) return
    const timer = window.setTimeout(() => {
      setPosition(end
        ? { item: (item + 1) % count, step: 0, paused: false, cycle: true }
        : { ...position, step: step + 1 })
    }, end ? 2800 : interval)
    return () => window.clearTimeout(timer)
  }, [position, visible, paused, reduced, end, cycle, item, count, step, interval])

  const select = (next: number) => setPosition({ item: next, step: 0, paused: false, cycle: false })
  const seek = (next: number) => setPosition({ item, step: next, paused: true, cycle: false })
  const toggle = () => setPosition(end && !cycle
    ? { item: (item + 1) % count, step: 0, paused: false, cycle: true }
    : { ...position, paused: !paused })
  return { ref, item, select, seek, toggle, end, reduced, paused, all: end && !cycle, step: reduced ? last : step }
}
