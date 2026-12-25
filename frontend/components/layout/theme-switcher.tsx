"use client"

import { Moon, Sun } from "lucide-react"
import { useTheme } from "next-themes"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

export function ThemeSwitcher({ className }: { className?: string }) {
  const { theme, resolvedTheme, setTheme } = useTheme()
  const [mounted, setMounted] = useState(false)

  useEffect(() => {
    // The saved theme is available only after mount. The first render must match the server.
    // eslint-disable-next-line react-hooks/set-state-in-effect -- required to avoid a hydration mismatch
    setMounted(true)
  }, [])

  useEffect(() => {
    if (!mounted) return
    if (theme !== "light" && theme !== "dark") {
      setTheme(resolvedTheme === "dark" ? "dark" : "light")
    }
  }, [mounted, resolvedTheme, setTheme, theme])

  const current = mounted && (theme === "dark" || (theme !== "light" && resolvedTheme === "dark"))
    ? "dark"
    : "light"
  const Icon = current === "dark" ? Moon : Sun

  return (
    <Button
      type="button"
      variant="outline"
      size="icon"
      className={cn("size-11", className)}
      data-theme-switch=""
      aria-label={mounted ? `${current === "dark" ? "Dark theme" : "Light theme"}. Activate to change theme.` : "Change theme"}
      onClick={() => setTheme(current === "dark" ? "light" : "dark")}
    >
      <Icon aria-hidden="true" />
    </Button>
  )
}
