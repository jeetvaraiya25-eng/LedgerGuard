"use client"

import { useEffect } from "react"

export function LandingMotion() {
  useEffect(() => {
    const reduced = matchMedia("(prefers-reduced-motion: reduce)")
    if (!window.IntersectionObserver || !Element.prototype.animate) return
    const visible = new Set<HTMLElement>()
    const animations = new Map<Element, Animation>()
    const depth = new Map<HTMLElement, number>()
    let frame = 0

    // Read all positions together. Only nearby groups receive depth updates.
    function drift() {
      frame = 0
      const height = window.innerHeight
      const positions = Array.from(visible, node => {
        const box = node.getBoundingClientRect()
        const distance = (box.top + box.height / 2 - height / 2) / height
        const travel = node.querySelector("h2") ? 40 : 20
        return { node, target: Math.max(-1, Math.min(1, distance)) * travel }
      })
      for (const { node, target } of positions) {
        const current = depth.get(node) ?? target
        const next = current + (target - current) * .14
        node.style.translate = `0 ${next}px`
        depth.set(node, next)
        if (Math.abs(next - target) > .15) schedule()
      }
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(drift)
    }

    // The exit boundary lies beyond the largest entrance translation. A
    // moving panel cannot reset its own trigger at the viewport edge.
    const entered = new Set<HTMLElement>()
    const exit = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (entry.isIntersecting) continue
        const node = entry.target as HTMLElement
        entered.delete(node)
        visible.delete(node)
        depth.delete(node)
        node.style.removeProperty("translate")
      }
    }, { rootMargin: "160px 0px" })

    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        const node = entry.target as HTMLElement
        const grid = node.hasAttribute("data-stagger")
        const heading = node.querySelector("h2")
        const parts = grid ? Array.from(node.children) : [node]
        if (!entry.isIntersecting || reduced.matches || entered.has(node)) continue
        entered.add(node)
        if (!grid && !node.closest("footer")) visible.add(node)
        const direction = entry.boundingClientRect.top < 0 ? -1 : 1
        if (heading || node.tagName === "DL" || node.hasAttribute("role")) {
          parts.push(...node.children)
        }
        parts.forEach((part, index) => {
          animations.get(part)?.cancel()
          const copy = Boolean(heading) && index > 0
          const distance = grid ? 18 : index ? 30 : 56
          const animation = part.animate([
            { opacity: 0, transform: `translateY(${direction * distance}px) scale(.965)`, filter: copy ? "blur(9px)" : "none" },
            { opacity: 1, transform: "translateY(0) scale(1)", filter: copy ? "blur(0)" : "none" },
          ], {
            duration: grid ? 540 : 1050,
            delay: index * (grid ? 18 : 85),
            easing: "cubic-bezier(.16,1,.3,1)",
            fill: "backwards",
          })
          animations.set(part, animation)
          animation.onfinish = () => animations.delete(part)
        })
        schedule()
      }
    }, { rootMargin: "-2% 0px -5% 0px" })

    function reset() {
      observer.disconnect()
      exit.disconnect()
      entered.clear()
      cancelAnimationFrame(frame)
      frame = 0
      animations.forEach(animation => animation.cancel())
      animations.clear()
      visible.forEach(node => node.style.removeProperty("translate"))
      visible.clear()
      depth.clear()
    }
    function configure() {
      reset()
      if (!reduced.matches) {
        document.querySelectorAll("#top [data-arrive], #top [data-stagger]").forEach(node => {
          exit.observe(node)
          observer.observe(node)
        })
      }
    }
    configure()
    window.addEventListener("scroll", schedule, { passive: true })
    reduced.addEventListener("change", configure)
    return () => {
      reset()
      reduced.removeEventListener("change", configure)
      window.removeEventListener("scroll", schedule)
    }
  }, [])
  return null
}
