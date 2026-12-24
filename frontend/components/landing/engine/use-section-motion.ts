"use client"

import { useMotionValueEvent, useScroll, useSpring, useTransform, type MotionValue, type Transition, type Variants } from "motion/react"
import { useCallback, useState, type RefObject } from "react"

/**
 * Motion for the reconciliation engine section, after the reference's section edges.
 *
 * Two layers work together:
 *
 * 1. Reveal states. Scroll position decides whether a group is "hidden", "shown" or "past"; the
 *    change then plays out with a fast-out, slow-in curve (or a critically damped spring for the
 *    engine), so elements arrive decisively, decelerate and keep settling after the scroll stops.
 *    Every state is reversible, so scrolling back plays the same motion backwards. Thresholds
 *    have hysteresis so a small scroll does not flicker between states.
 * 2. Depth. A spring-smoothed copy of the scroll position drifts the copy and the engine at
 *    different rates, which gives the section momentum and parallax.
 *
 * The replay runs independently of scrolling.
 *
 * Exits are timed against the next section, not against an empty page: each group fades only once
 * most of it has scrolled past the top, by which time the workflow heading is already rising
 * below it. The heading leaves first (it is nearest the top), then the diagram.
 */

export type RevealState = "hidden" | "shown" | "past"

/** Expo-style deceleration: a decisive start that settles gently. */
export const EASE_OUT: Transition["ease"] = [0.16, 1, 0.3, 1]
/** Leaving: accelerate away instead of stopping. */
export const EASE_IN_OUT: Transition["ease"] = [0.65, 0, 0.35, 1]

const blur = (px: number) => `blur(${px}px)`

/** The heading block: children cascade in, and leave in reverse order. */
export const headVariants: Variants = {
  hidden: { transition: { staggerChildren: 0.04, staggerDirection: -1 } },
  shown: { transition: { staggerChildren: 0.085, delayChildren: 0.02 } },
  past: { transition: { staggerChildren: 0.05 } },
}

/**
 * The heading is two groups: eyebrow and headline, then description and tabs. On desktop both
 * follow one state, and these delays reproduce a single five-step cascade (0.085 s apart in,
 * 0.05 s apart out, reverse order when hidden). On narrow screens each group runs `headVariants`
 * from its own trigger.
 */
export const titleGroupVariants: Variants = {
  hidden: { transition: { staggerChildren: 0.04, staggerDirection: -1, delayChildren: 0.08 } },
  shown: { transition: { staggerChildren: 0.085, delayChildren: 0.02 } },
  past: { transition: { staggerChildren: 0.05 } },
}
export const asideGroupVariants: Variants = {
  hidden: { transition: { staggerChildren: 0.04, staggerDirection: -1 } },
  shown: { transition: { staggerChildren: 0.085, delayChildren: 0.02 + 3 * 0.085 } },
  past: { transition: { staggerChildren: 0.05, delayChildren: 0.15 } },
}

/** Eyebrow, description, tabs, caption. */
export const copyVariants: Variants = {
  hidden: { opacity: 0, y: 44, scale: 0.985, filter: blur(12), transition: { duration: 0.55, ease: EASE_IN_OUT } },
  shown: { opacity: 1, y: 0, scale: 1, filter: blur(0), transition: { duration: 1.05, ease: EASE_OUT } },
  past: { opacity: 0, y: -52, scale: 0.985, filter: blur(10), transition: { duration: 0.7, ease: EASE_IN_OUT } },
}

/** A headline line inside its mask: rises in, and lifts out through the top of the mask. */
export const lineVariants: Variants = {
  hidden: { y: "112%", opacity: 0, filter: blur(10), transition: { duration: 0.55, ease: EASE_IN_OUT } },
  shown: { y: "0%", opacity: 1, filter: blur(0), transition: { duration: 1.15, ease: EASE_OUT } },
  past: { y: "-70%", opacity: 0, filter: blur(10), transition: { duration: 0.75, ease: EASE_IN_OUT } },
}

/** No overshoot: damping ratio about 1.1, so it decelerates into place without a bounce. */
const settle = { type: "spring", stiffness: 70, damping: 18.5, mass: 1 } as const

/** The glass engine resolves from a smaller, softened state and settles on a spring. */
export const engineVariants: Variants = {
  hidden: { opacity: 0, y: 96, scale: 0.84, filter: blur(18), transition: { duration: 0.6, ease: EASE_IN_OUT } },
  shown: {
    opacity: 1,
    y: 0,
    scale: 1,
    filter: blur(0),
    transition: {
      ...settle,
      delay: 0.08,
      opacity: { duration: 0.7, ease: EASE_OUT, delay: 0.08 },
      filter: { duration: 1.1, ease: EASE_OUT, delay: 0.08 },
    },
  },
  past: { opacity: 0, y: -70, scale: 0.92, filter: blur(12), transition: { duration: 0.85, ease: EASE_IN_OUT, delay: 0.08 } },
}

/** Rails, labels, records and the readout: the deepest layer, a beat behind the engine. */
export const fieldVariants: Variants = {
  hidden: { opacity: 0, y: 36, filter: blur(0), transition: { duration: 0.5, ease: EASE_IN_OUT } },
  shown: { opacity: 1, y: 0, filter: blur(0), transition: { duration: 1.1, ease: EASE_OUT, delay: 0.2 } },
  past: { opacity: 0, y: -40, filter: blur(6), transition: { duration: 0.8, ease: EASE_IN_OUT, delay: 0.16 } },
}

export type Thresholds = { show: number; hide: number; leave: number; back: number }

export function useRevealState(value: MotionValue<number>, exit: MotionValue<number>, t: Thresholds, enabled: boolean): RevealState {
  const [state, setState] = useState<RevealState>("hidden")
  const { show, hide, leave, back } = t
  const update = useCallback(() => {
    if (!enabled) return
    const v = value.get()
    const x = exit.get()
    setState((prev) => {
      if (x > leave || (prev === "past" && x > back)) return "past"
      if (v >= show) return "shown"
      if (v <= hide) return "hidden"
      // Between the thresholds keep what is on screen; coming back from "past" means shown.
      return prev === "past" ? "shown" : prev
    })
  }, [enabled, value, exit, show, hide, leave, back])
  useMotionValueEvent(value, "change", update)
  useMotionValueEvent(exit, "change", update)
  return enabled ? state : "shown"
}

export function useSectionMotion({
  sectionRef,
  headRef,
  titleRef,
  asideRef,
  diagramRef,
  reduced,
}: {
  sectionRef: RefObject<HTMLElement | null>
  headRef: RefObject<HTMLElement | null>
  /** Narrow screens only: the eyebrow and headline, and the description and tabs, reveal on their own. */
  titleRef: RefObject<HTMLElement | null>
  asideRef: RefObject<HTMLElement | null>
  diagramRef: RefObject<HTMLElement | null>
  reduced: boolean
}) {
  // Entrances: 0 when the element's top meets the bottom of the viewport, 1 at the top.
  const { scrollYProgress: headIn } = useScroll({ target: headRef, offset: ["start end", "start start"] })
  const { scrollYProgress: diagIn } = useScroll({ target: diagramRef, offset: ["start end", "start start"] })
  // Exits: each group leaves near the top of the viewport.
  const { scrollYProgress: sectionOut } = useScroll({ target: sectionRef, offset: ["end end", "end start"] })
  const { scrollYProgress: headOut } = useScroll({ target: headRef, offset: ["end 45%", "end start"] })
  const { scrollYProgress: diagOut } = useScroll({ target: diagramRef, offset: ["end 30%", "end start"] })

  const enabled = !reduced
  const head = useRevealState(
    headIn,
    headOut,
    { show: 0.16, hide: 0.05, leave: 0.35, back: 0.2 },
    enabled,
  )
  // On a phone the heading block is taller than a third of the screen, so one trigger for all of
  // it would finish the description's reveal below the fold. Each group starts once it is about
  // 30% into the viewport and leaves near the top, with the same curves as on desktop.
  const narrowIn = { show: 0.3, hide: 0.12, leave: 0.3, back: 0.15 }
  const { scrollYProgress: titleIn } = useScroll({ target: titleRef, offset: ["start end", "start start"] })
  const { scrollYProgress: titleOut } = useScroll({ target: titleRef, offset: ["end 30%", "end start"] })
  const { scrollYProgress: asideIn } = useScroll({ target: asideRef, offset: ["start end", "start start"] })
  const { scrollYProgress: asideOut } = useScroll({ target: asideRef, offset: ["end 30%", "end start"] })
  const title = useRevealState(titleIn, titleOut, narrowIn, enabled)
  const aside = useRevealState(asideIn, asideOut, narrowIn, enabled)

  // The diagram leaves with the end of the section, not of the engine graphic: on narrow screens
  // the readout and caption sit below the graphic, and must stay until they reach the top.
  const diagram = useRevealState(
    diagIn,
    sectionOut,
    { show: 0.2, hide: 0.06, leave: 0.75, back: 0.6 },
    enabled,
  )

  // Depth: a spring-smoothed scroll position, so the drift carries a little momentum.
  const { scrollYProgress: span } = useScroll({ target: sectionRef, offset: ["start end", "start start"] })
  const enter = useSpring(span, { stiffness: 120, damping: 28, mass: 0.6 })
  const leave = useSpring(diagOut, { stiffness: 120, damping: 28, mass: 0.6 })
  const drift =
    (into: number, out: number) =>
    ([e, l]: number[]) =>
      reduced ? 0 : into * (1 - e) - out * l
  const headDrift = useTransform([enter, leave], drift(34, 46))
  const engineDrift = useTransform([enter, leave], drift(70, 30))
  const fieldDrift = useTransform([enter, leave], drift(24, 14))

  return { head, title, aside, diagram, headDrift, engineDrift, fieldDrift }
}
