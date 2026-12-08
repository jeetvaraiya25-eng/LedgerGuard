import {
  Check,
  CircleAlert,
  Clock,
  Info,
  Minus,
  TriangleAlert,
} from "lucide-react"

import { cn } from "@/lib/utils"
import { statusPresentation, type StatusTone } from "@/lib/status"

const icons = {
  success: Check,
  warning: TriangleAlert,
  error: CircleAlert,
  info: Info,
  pending: Clock,
  neutral: Minus,
} as const

export function StatusBadge({
  tone,
  children,
  className,
}: {
  tone: StatusTone
  children?: string
  className?: string
}) {
  const presentation = statusPresentation[tone]
  const Icon = icons[tone]
  const label = children ?? presentation.label
  return (
    <span
      className={cn(
        "inline-flex min-h-7 items-center gap-1.5 rounded-md border px-2 py-1 text-sm font-medium",
        presentation.className,
        className,
      )}
    >
      <Icon aria-hidden="true" className="size-3.5" />
      <span>{label}</span>
    </span>
  )
}
