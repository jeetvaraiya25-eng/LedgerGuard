export const statusTones = [
  "success",
  "warning",
  "error",
  "info",
  "pending",
  "neutral",
] as const

export type StatusTone = (typeof statusTones)[number]

export const statusPresentation: Record<
  StatusTone,
  { label: string; className: string }
> = {
  success: {
    label: "Success",
    className: "border-success/40 bg-success/10 text-success",
  },
  warning: {
    label: "Warning",
    className: "border-warning/40 bg-warning/15 text-warning",
  },
  error: {
    label: "Error",
    className: "border-destructive/40 bg-destructive/10 text-destructive",
  },
  info: {
    label: "Information",
    className: "border-info/40 bg-info/10 text-info",
  },
  pending: {
    label: "Pending",
    className: "border-warning/40 bg-warning/10 text-warning",
  },
  neutral: {
    label: "Neutral",
    className: "border-border bg-muted text-muted-foreground",
  },
}
