"use client"

import { MotionConfig } from "motion/react"
import { useRef, useState } from "react"
import Link from "next/link"
import { ArrowDown, ArrowUpRight } from "lucide-react"

import { ReconciliationEngine, type ReplayHandle } from "../engine/reconciliation-engine"
import { ClosingHorizon } from "../closing/closing-horizon"
import { PaymentSlip } from "./payment-slip"
import styles from "./hero.module.css"

const tour = [
  ["replay", "Match records"], ["how", "Investigate"], ["safety", "Check evidence"],
  ["resilience", "Test recovery"], ["benchmarks", "Compare results"],
]

export function LandingHero({ children }: { children: React.ReactNode }) {
  const [step, setStep] = useState<number | null>(null)
  const [example, select] = useState(0)
  const replay = useRef<ReplayHandle>(null)
  return (
    <MotionConfig reducedMotion="user">
      <section aria-labelledby="hero-title" className={styles.hero}>
        <div className={styles.layout}>
          <div className={styles.copy}>
            <p className={styles.eyebrow}>Financial reconciliation</p>
            <h1 id="hero-title">
              <span>Match payments.</span>{" "}
              <span>Explain the gaps.</span>
            </h1>
            <p className={styles.body}>
              Compare bank statements, ledger entries and invoices. See what matches and what needs a second look.
            </p>
            <div className={styles.actions}>
              <Link href="/signup">Get started <ArrowUpRight size={18} aria-hidden="true" /></Link>
              <a href="#product" onClick={() => replay.current?.show(example)}>See how it works <ArrowDown size={16} aria-hidden="true" /></a>
            </div>
          </div>
          <PaymentSlip index={example} select={(index) => {
            select(index)
            replay.current?.show(index)
          }} />
        </div>
      </section>
      <ReconciliationEngine ref={replay} />
      {children}
      <ClosingHorizon onReplay={() => { setStep(0); replay.current?.restart() }} />
      {step !== null && (
        <nav aria-label="Product demo" className={styles.tour}>
          <span aria-live="polite">{step + 1}/{tour.length}　{tour[step][1]}</span>
          {step > 0 && <a href={"#" + tour[step - 1][0]} onClick={() => setStep(step - 1)}>Back</a>}
          {step < tour.length - 1 && <a href={"#" + tour[step + 1][0]} onClick={() => setStep(step + 1)}>Next →</a>}
          <button type="button" onClick={() => setStep(null)}>End demo</button>
        </nav>
      )}
    </MotionConfig>
  )
}
