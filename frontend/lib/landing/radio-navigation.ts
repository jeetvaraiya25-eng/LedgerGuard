import type { KeyboardEvent } from "react"

/** Keep keyboard and pointer selection on the same replay path. */
export function navigateRadios(event: KeyboardEvent<HTMLDivElement>) {
  const items = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('button[role="radio"]'))
  const index = items.findIndex((item) => item === event.target)
  if (index < 0 || event.altKey || event.ctrlKey || event.metaKey) return
  const next: Record<string, number> = {
    ArrowLeft: (index + items.length - 1) % items.length,
    ArrowUp: (index + items.length - 1) % items.length,
    ArrowRight: (index + 1) % items.length,
    ArrowDown: (index + 1) % items.length,
    Home: 0,
    End: items.length - 1,
  }
  const target = items[next[event.key]]
  if (!target) return
  event.preventDefault()
  target.focus()
  target.click()
}
