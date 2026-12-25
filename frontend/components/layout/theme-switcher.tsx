"use client"

import { Monitor, Moon, Sun } from "lucide-react"
import { useTheme } from "next-themes"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

const themes = ["light", "dark", "system"] as const

const labels = {
  light: "Light theme",
  dark: "Dark theme",
  system: "System theme",
} as const

export function ThemeSwitcher({ className }: { className?: string }) {
  const { theme, setTheme } = useTheme()
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    // The saved theme is available only after mount. The first render must match the server.
    // eslint-disable-next-line react-hooks/set-state-in-effect -- required to avoid a hydration mismatch
    setMounted(true)
  }, [])

  const current = themes.includes(theme as (typeof themes)[number])
    ? (theme as (typeof themes)[number])
    : "system"
  const Icon = !mounted ? Monitor : current === "dark" ? Moon : current === "light" ? Sun : Monitor

  return (
    <Button
      type="button"
      variant="outline"
      size="icon"
      className={cn("size-11", className)}
      data-theme-switch=""
      aria-label={mounted ? `${labels[current]}. Activate to change theme.` : "Change theme"}
      onClick={() => {
        const index = themes.indexOf(current)
        const next = themes[(index + 1) % themes.length]
        setTheme(next)
      }}
    >
      <Icon aria-hidden="true" />
    </Button>
  )
}
