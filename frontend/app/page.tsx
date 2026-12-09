import { SiteHeader } from "@/components/layout/site-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

const capabilities = [
  {
    id: "reconciliation",
    title: "Autonomous reconciliation",
    status: "Planned",
    tone: "pending",
    body: "The product is intended to compare bank statements, accounting ledgers, and invoices, then propose matches and exceptions. The matching engine is not running.",
  },
  {
    id: "verification",
    title: "Independent verification",
    status: "Planned",
    tone: "pending",
    body: "A separate check is planned before a proposed match is treated as settled. That verification step is not built.",
  },
  {
    id: "resilience",
    title: "Fault-tolerant execution",
    status: "Planned",
    tone: "pending",
    body: "A run should be able to resume from the last committed step after an interruption. The orchestrator and resilience lab are not operational.",
  },
  {
    id: "review",
    title: "Human review",
    status: "Planned",
    tone: "pending",
    body: "A person accepts anything deterministic rules cannot settle. There is no review queue yet.",
  },
  {
    id: "evaluation",
    title: "Reproducible evaluation",
    status: "Planned",
    tone: "pending",
    body: "Later evaluation will use clearly synthetic records and saved baselines. No benchmark results exist.",
  },
] as const

export default function HomePage() {
  return (
    <div id="top" className="min-h-full">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-background focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <SiteHeader />
      <main id="content" className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
        <section className="max-w-3xl">
          <p className="text-sm font-medium text-muted-foreground">Financial reconciliation, in development</p>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
            Review the match before the books close.
          </h1>
          <p className="mt-4 text-base leading-7 text-muted-foreground">
            LedgerGuard is a solo project for comparing source documents, investigating differences, and leaving a
            person in control of anything the system cannot settle. This page describes the product direction. It is
            not a signed-in workspace.
          </p>
        </section>

        <section className="mt-10 grid gap-4 md:grid-cols-2">
          {capabilities.map((item) => (
            <Card key={item.id} id={item.id} className="rounded-lg">
              <CardHeader>
                <div className="flex items-start justify-between gap-3">
                  <CardTitle>{item.title}</CardTitle>
                  <StatusBadge tone={item.tone}>{item.status}</StatusBadge>
                </div>
              </CardHeader>
              <CardContent>
                <p className="text-base leading-7 text-muted-foreground">{item.body}</p>
              </CardContent>
            </Card>
          ))}
        </section>

        <section id="status" className="mt-12 max-w-3xl">
          <h2 className="text-xl font-semibold tracking-tight">What is implemented</h2>
          <ul className="mt-4 space-y-3 text-base leading-7 text-foreground">
            <li className="flex items-start gap-3">
              <StatusBadge tone="success">Available</StatusBadge>
              <span>This public site, light and dark themes, and the shared visual system.</span>
            </li>
            <li className="flex items-start gap-3">
              <StatusBadge tone="success">Available</StatusBadge>
              <span>A FastAPI process with separate liveness and database readiness checks.</span>
            </li>
            <li className="flex items-start gap-3">
              <StatusBadge tone="success">Available</StatusBadge>
              <span>Profile and workspace tables, with row level security defined in the database.</span>
            </li>
            <li className="flex items-start gap-3">
              <StatusBadge tone="success">Available</StatusBadge>
              <span>
                Email, Google, and GitHub sign-in screens, email confirmation, password recovery, logout, and
                protected account routes. Live inbox delivery and provider consent still need a manual check.
              </span>
            </li>
          </ul>
          <p className="mt-6 text-base leading-7 text-muted-foreground">
            <a className="underline-offset-4 hover:underline" href="/login">
              Sign in
            </a>{" "}
            opens the account form. Production authentication is not configured until the site is deployed.
          </p>
        </section>
      </main>
      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-6 text-sm leading-6 text-muted-foreground sm:px-6">
          <p>LedgerGuard is owned by Jeet Varaiya. It is a solo entry in the Zyrelyx Global AI Hackathon 2026.</p>
          <p>
            <a
              className="underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
              href="https://github.com/jeetvaraiya25-eng/LedgerGuard"
            >
              Repository
            </a>
          </p>
        </div>
      </footer>
    </div>
  )
}
