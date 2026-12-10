import Link from "next/link"

import { Logo } from "@/components/brand/logo"
import { SiteHeader } from "@/components/layout/site-header"

const steps = [
  ["Match", "Deterministic rules compare bank, ledger, and invoice rows before any model is called."],
  ["Investigate", "An investigator proposes an explanation and must cite source records."],
  ["Verify", "A separate verifier checks the proposal without treating the narrative as proof."],
  ["Authorize", "An integrity gate recomputes the cents. Agreement between agents cannot override it."],
  ["Review", "A person decides what the rules and the gate leave open. That decision is not a payment."],
]

export default function HomePage() {
  return (
    <div id="top" className="min-h-full bg-background">
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:bg-card focus:px-3 focus:py-2">Skip to content</a>
      <SiteHeader />
      <main id="content">
        <section className="mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 lg:grid-cols-[1.1fr_0.9fr] lg:py-16">
          <div>
            <p className="text-sm font-medium text-primary">LedgerGuard</p>
            <h1 className="mt-3 text-4xl font-semibold tracking-tight text-foreground sm:text-5xl">
              Financial reconciliation that stays reliable, even when AI fails.
            </h1>
            <p className="mt-4 max-w-xl text-base leading-7 text-muted-foreground">
              LedgerGuard lines up bank statements, accounting ledgers, and invoices. Exact matches can be authorized by rules. Everything else stays visible until a person accepts it.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link href="/app" className="inline-flex h-11 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground">Open workspace</Link>
              <Link href="/login" className="inline-flex h-11 items-center rounded-md border border-border px-4 text-sm font-medium">Sign in</Link>
            </div>
          </div>
          <div className="rounded-md border border-border bg-card p-4 shadow-sm" aria-hidden="true">
            <div className="mb-3 flex items-center gap-2 text-sm font-medium">
              <Logo className="size-6 text-primary" />
              Interface preview
            </div>
            <div className="grid grid-cols-2 gap-2 text-sm">
              <div className="rounded-md bg-muted p-3"><p className="text-muted-foreground">Automatic</p><p className="num text-xl font-semibold">16</p></div>
              <div className="rounded-md bg-muted p-3"><p className="text-muted-foreground">In review</p><p className="num text-xl font-semibold">1</p></div>
            </div>
            <div className="mt-3 h-2 overflow-hidden rounded-sm bg-muted">
              <div className="h-full w-4/5 bg-[#059669]" />
            </div>
            <p className="mt-3 text-xs leading-5 text-muted-foreground">Preview of the workspace layout. The 16 figure is the recorded deterministic authorization count on the synthetic v1 sample, not a live customer book.</p>
          </div>
        </section>
        <section id="product" className="border-t border-border">
          <div className="mx-auto grid max-w-6xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-2">
            <div>
              <h2 className="text-2xl font-semibold tracking-tight">The close is a matching problem with a paper trail.</h2>
              <p className="mt-3 text-base leading-7 text-muted-foreground">A bank row, a ledger line, and an invoice can describe one payment and still disagree on date, reference, or amount. The expensive work is the exception, and the exception needs evidence.</p>
            </div>
            <div>
              <h2 className="text-2xl font-semibold tracking-tight">The model proposes. The gate decides.</h2>
              <p className="mt-3 text-base leading-7 text-muted-foreground">LedgerGuard keeps deterministic matching, investigation, verification, integrity, and human review as separate steps. A failed model call can fall back to the rules. It cannot post a settlement the gate rejected.</p>
            </div>
          </div>
        </section>
        <section id="safety" className="border-t border-border bg-card">
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
            <h2 className="text-2xl font-semibold tracking-tight">How a run moves</h2>
            <ol className="mt-6 grid gap-3 md:grid-cols-5">
              {steps.map(([title, body], index) => (
                <li key={title} className="rounded-md border border-border bg-background p-4">
                  <p className="text-xs font-medium text-muted-foreground">0{index + 1}</p>
                  <h3 className="mt-2 font-semibold">{title}</h3>
                  <p className="mt-2 text-sm leading-6 text-muted-foreground">{body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>
        <section id="resilience" className="border-t border-border">
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
            <h2 className="text-2xl font-semibold tracking-tight">Failure is part of the design</h2>
            <p className="mt-3 max-w-3xl text-base leading-7 text-muted-foreground">Retries, a process-local circuit breaker, and checkpoints are in the product. Restored allocations are checked again. The Resilience Lab can run approved synthetic faults with a fake provider. That is not a claim about a live second provider.</p>
          </div>
        </section>
        <section id="evaluation" className="border-t border-border bg-card">
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
            <h2 className="text-2xl font-semibold tracking-tight">Evaluation stays labeled</h2>
            <p className="mt-3 max-w-3xl text-base leading-7 text-muted-foreground">On the committed synthetic v1 sample, deterministic matching scored 22 of 25 scenarios with 0 wrongful automatic resolutions. Fake single-agent and multi-agent runs did not improve that score. Live Gemini has been smoke-tested. It has not been shown to raise accuracy. The benchmarks page keeps the source of each figure.</p>
            <Link href="/login" className="mt-6 inline-flex h-11 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground">Sign in</Link>
          </div>
        </section>
      </main>
      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-6 text-sm leading-6 text-muted-foreground sm:px-6">
          <p>LedgerGuard is owned by Jeet Varaiya. It is a solo entry in the Zyrelyx Global AI Hackathon 2026. It does not execute payments.</p>
          <p><a className="underline-offset-4 hover:underline" href="https://github.com/jeetvaraiya25-eng/LedgerGuard">Repository</a></p>
        </div>
      </footer>
    </div>
  )
}
