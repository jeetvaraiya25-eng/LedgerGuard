import Link from "next/link"

import { SiteFooter } from "@/components/landing/site-footer"
import { BenchmarkPanel } from "@/components/landing/benchmark-panel"
import { HeroPreview } from "@/components/landing/hero-preview"
import { ResilienceDemo } from "@/components/landing/resilience-demo"
import { SafetyPanel } from "@/components/landing/safety-panel"
import { SourceFlow } from "@/components/landing/source-flow"
import { Workflow } from "@/components/landing/workflow"
import { SiteHeader } from "@/components/layout/site-header"

const trust = ["Evidence-driven decisions", "Independent integrity checks", "Built-in fault recovery"]

export default function HomePage() {
  return (
    <div id="top" className="min-h-full bg-background">
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:bg-card focus:px-3 focus:py-2">
        Skip to content
      </a>
      <SiteHeader />
      <main id="content">
        <section className="relative overflow-hidden border-b border-border">
          <div className="lg-hero-wash pointer-events-none absolute inset-0" aria-hidden="true" />
          <div className="relative mx-auto grid max-w-6xl items-center gap-8 px-4 py-12 sm:px-6 lg:grid-cols-[minmax(0,0.92fr)_minmax(0,1.08fr)] lg:py-16">
            <div>
              <p className="text-xs font-semibold tracking-[0.16em] text-primary uppercase">Autonomous financial intelligence</p>
              <h1 className="mt-3 max-w-xl text-4xl font-semibold tracking-tight text-balance text-foreground sm:text-5xl lg:text-[3.25rem] lg:leading-[1.05]">
                Financial reconciliation that stays reliable, even when AI fails.
              </h1>
              <p className="mt-4 max-w-xl text-base leading-7 text-muted-foreground">
                Reconcile complex financial records with autonomous AI agents, independent financial verification and built-in fault recovery.
              </p>
              <div className="mt-6 flex flex-wrap gap-3">
                <Link href="/signup" className="inline-flex h-11 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
                  Get started
                </Link>
                <a href="#demo" className="inline-flex h-11 items-center rounded-md border border-border bg-card px-4 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
                  Explore demo
                </a>
              </div>
              <ul className="mt-6 flex flex-col gap-2 text-sm text-muted-foreground sm:flex-row sm:flex-wrap sm:gap-x-5">
                {trust.map((item) => (
                  <li key={item} className="flex items-center gap-2">
                    <span className="size-1.5 rounded-full bg-primary" aria-hidden="true" />
                    {item}
                  </li>
                ))}
              </ul>
            </div>
            <HeroPreview />
          </div>
        </section>

        <section id="product" className="scroll-mt-24 border-b border-border">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <h2 className="max-w-2xl text-3xl font-semibold tracking-tight">Three financial sources. One verified decision.</h2>
            <p className="mt-3 max-w-2xl text-base leading-7 text-muted-foreground">
              A bank row, a ledger line, and an invoice can describe the same payment and still disagree. LedgerGuard keeps each source visible and only authorizes what the evidence supports.
            </p>
            <div className="mt-8">
              <SourceFlow />
            </div>
          </div>
        </section>

        <section id="how" className="scroll-mt-24 border-b border-border bg-card/60">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <h2 className="text-3xl font-semibold tracking-tight">How LedgerGuard works</h2>
            <p className="mt-3 max-w-3xl text-base leading-7 text-muted-foreground">
              Rules run first. Models are used only for what the rules cannot settle, and their agreement cannot override the financial integrity gate.
            </p>
            <div className="mt-8">
              <Workflow />
            </div>
          </div>
        </section>

        <section id="safety" className="scroll-mt-24 border-b border-border">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <h2 className="max-w-2xl text-3xl font-semibold tracking-tight">AI proposes. Financial evidence decides.</h2>
            <p className="mt-3 max-w-2xl text-base leading-7 text-muted-foreground">
              The integrity gate is deterministic. It recomputes the cents from the source records. It is not another language model, and it is not a regulatory certification.
            </p>
            <div className="mt-8">
              <SafetyPanel />
            </div>
          </div>
        </section>

        <section id="resilience" className="scroll-mt-24 border-b border-border bg-card/60">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <h2 className="text-3xl font-semibold tracking-tight">Built to recover. Designed to stay safe.</h2>
            <p className="mt-3 max-w-3xl text-base leading-7 text-muted-foreground">
              Select a fault to see the recovery sequence. Previously authorized decisions stay protected. Cases without support stay unresolved.
            </p>
            <div className="mt-8">
              <ResilienceDemo />
            </div>
          </div>
        </section>

        <section id="benchmarks" className="scroll-mt-24 border-b border-border">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <h2 className="text-3xl font-semibold tracking-tight">Measured performance. Transparent results.</h2>
            <p className="mt-3 max-w-3xl text-base leading-7 text-muted-foreground">
              These figures are the recorded deterministic matcher and the exact-match reference on the synthetic v1 development dataset.
            </p>
            <div className="mt-8">
              <BenchmarkPanel />
            </div>
          </div>
        </section>

        <section className="bg-[#0F172A] text-white dark:bg-[#020617]">
          <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-14 sm:px-6 md:flex-row md:items-end md:justify-between">
            <div className="max-w-xl">
              <h2 className="text-3xl font-semibold tracking-tight">See financial reconciliation in a new way.</h2>
              <p className="mt-3 text-base leading-7 text-[#CBD5E1]">
                Explore an evidence-driven workflow. Rules authorize what they can prove. Everything else stays visible until a person accepts it.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link href="/signup" className="inline-flex h-11 items-center rounded-md bg-[#2563EB] px-4 text-sm font-medium text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
                Get started
              </Link>
              <a href="#demo" className="inline-flex h-11 items-center rounded-md border border-white/20 px-4 text-sm font-medium text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
                Explore demo
              </a>
            </div>
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  )
}
