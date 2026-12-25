import type { Viewport } from "next"
import { LandingMotion } from "@/components/landing/landing-motion"
import { SiteFooter } from "@/components/landing/site-footer"
import { CaseComparison } from "@/components/landing/benchmarks/case-comparison"
import { interTight } from "@/components/landing/hero/font"
import { LandingHero } from "@/components/landing/hero/landing-hero"
import { RecoveryTrace } from "@/components/landing/resilience/recovery-trace"
import { SettlementChecks } from "@/components/landing/integrity/settlement-checks"
import { WorkflowJourney } from "@/components/landing/workflow/workflow-journey"
import { SiteHeader } from "@/components/layout/site-header"

// Safari keeps the previous page's top-bar tint after back navigation; name the landing colour explicitly.
export const viewport: Viewport = { themeColor: "#f6f7f7" }

export default function HomePage() {
  return (
    <div id="top" className={`lg-light min-h-full bg-background text-foreground ${interTight.variable}`} style={{ fontFamily: "var(--font-landing)" }}>
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:bg-card focus:px-3 focus:py-2">
        Skip to content
      </a>
      <LandingMotion />
      <SiteHeader />
      <main id="content">
        <LandingHero>
          <WorkflowJourney />

          <SettlementChecks />

          <RecoveryTrace />

          <CaseComparison />
        </LandingHero>
      </main>
      <SiteFooter />
    </div>
  )
}
