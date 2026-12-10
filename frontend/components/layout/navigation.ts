import {
  ClipboardCheck,
  FilePlus2,
  FlaskConical,
  LayoutDashboard,
  ListChecks,
  ScrollText,
  Settings,
  Sparkles,
  Waypoints,
} from "lucide-react"

export const publicSections = [
  { href: "#product", label: "Product" },
  { href: "#how", label: "How it works" },
  { href: "#safety", label: "Financial safety" },
  { href: "#resilience", label: "Resilience" },
  { href: "#benchmarks", label: "Benchmarks" },
] as const

export const productNav = [
  {
    label: "Work",
    items: [
      { href: "/app", label: "Overview", icon: LayoutDashboard },
      { href: "/app/new", label: "New reconciliation", icon: FilePlus2 },
      { href: "/app/runs", label: "Reconciliations", icon: ListChecks },
      { href: "/app/reviews", label: "Review queue", icon: ClipboardCheck },
    ],
  },
  {
    label: "Evidence",
    items: [
      { href: "/app/agents", label: "AI agents", icon: Sparkles },
      { href: "/app/resilience", label: "Resilience Lab", icon: FlaskConical },
      { href: "/app/benchmarks", label: "Benchmarks", icon: Waypoints },
    ],
  },
  {
    label: "Account",
    items: [
      { href: "/app/audit", label: "Audit logs", icon: ScrollText },
      { href: "/app/settings", label: "Settings", icon: Settings },
    ],
  },
] as const
