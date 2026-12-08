import {
  Activity,
  ClipboardCheck,
  FileSearch,
  FlaskConical,
  LayoutDashboard,
  ScrollText,
  Settings,
  ShieldCheck,
  Wallet,
} from "lucide-react"

export const publicSections = [
  { href: "#reconciliation", label: "Reconciliation" },
  { href: "#verification", label: "Verification" },
  { href: "#review", label: "Review" },
  { href: "#evaluation", label: "Evaluation" },
  { href: "#status", label: "Status" },
] as const

export const plannedModules = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "Reconciliation Runs", icon: FileSearch },
  { label: "Transactions", icon: Wallet },
  { label: "Agent Activity", icon: Activity },
  { label: "Review Queue", icon: ClipboardCheck },
  { label: "Resilience Lab", icon: FlaskConical },
  { label: "Benchmarks", icon: ShieldCheck },
  { label: "Audit Logs", icon: ScrollText },
  { label: "Settings", icon: Settings },
] as const
