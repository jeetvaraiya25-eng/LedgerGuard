"use client"

import { useEffect, useRef, useState } from "react"
import { motion, useInView } from "motion/react"
import { ArrowRight, BookOpenText, Check, FileSearch, Landmark, Pause, Play, ReceiptText, RotateCcw, ShieldCheck } from "lucide-react"

import { formatCents } from "@/lib/formatters/money"
import { integrityCases } from "@/lib/landing/integrity"
import { usePrefersReducedMotion } from "@/lib/landing/use-reduced-motion"
import { aiStages, algorithmStages, integrityStage, philosophy, routes } from "@/lib/landing/workflow"
import styles from "./workflow.module.css"

const icons = [Landmark, BookOpenText, ReceiptText]
const stages = [...algorithmStages, ...aiStages, integrityStage]
const fast = [
  { name: "Matcher", icon: FileSearch, status: "Exact match", detail: "The reference, amount and date match." },
  { name: "Integrity gate", icon: ShieldCheck, status: "Authorized", detail: "The original records balance to the cent." },
]
const assisted = [
  { name: "Investigator", icon: FileSearch, status: "Full settlement proposed", detail: "The references match, so the investigator proposes closing the invoice." },
  { name: "Verifier", icon: BookOpenText, status: "Proposal supported", detail: "The verifier agrees despite the shortfall. Only the integrity gate can authorize the match." },
  { name: "Integrity gate", icon: ShieldCheck, status: "Held for human review", detail: integrityCases.find((item) => item.id === "proposal")!.result.text },
]
const curve = [0.18, 0.85, 0.24, 1] as const

export function WorkflowJourney() {
  const [ai, setAI] = useState(false)
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const reduced = usePrefersReducedMotion()
  const ref = useRef<HTMLDivElement>(null)
  const visible = useInView(ref, { amount: 0.18 })
  const steps = ai ? assisted : fast
  const current = steps[index]
  const last = index === steps.length - 1
  const example = integrityCases.find((item) => item.id === (ai ? "proposal" : "rule"))!
  const [bank, , invoice] = example.rows
  const gap = invoice.amountCents - bank.amountCents
  const running = playing && !reduced && !last

  useEffect(() => {
    if (!visible || !running) return
    const timer = window.setTimeout(() => setIndex(index + 1), 4800)
    return () => window.clearTimeout(timer)
  }, [visible, running, index, ai])

  const choose = (next: number) => {
    setPlaying(false)
    setIndex(next)
  }

  return (
    <section className={styles.section} id="how" aria-labelledby="workflow-title">
      <div data-arrive="" className={styles.intro}>
        <div>
          <p className={styles.label}>How LedgerGuard works</p>
          <h2 id="workflow-title">{philosophy.map((line) => <span key={line}>{line} </span>)}</h2>
        </div>
        <div className={styles.aside}>
          <p>Clear matches skip AI. For exceptions, one agent proposes a match and another checks the evidence.</p>
          <div role="group" aria-label="Choose a workflow" className={styles.switcher}>
            {routes.map((route) => (
              <button key={route.id} type="button" aria-pressed={ai === (route.id === "ai")} onClick={() => {
                setAI(route.id === "ai")
                setIndex(0)
                setPlaying(!reduced)
              }}>{route.label}</button>
            ))}
          </div>
        </div>
      </div>
      <div className="sr-only">
        <ol>{stages.map((stage) => (
          <li key={stage.id}>{stage.name}. {stage.method}. {stage.kind === "ai" ? "AI agent, used only for cases the rules cannot settle." : "Deterministic, no LLM tokens."}</li>
        ))}</ol>
        {routes.map((route) => <p key={route.id}>{route.source} {route.summary}</p>)}
      </div>
      <motion.div ref={ref} className={styles.book} initial={false}
        animate={visible && !reduced ? { opacity: [0.72, 1], y: [18, 0], filter: ["blur(4px)", "blur(0px)"] } : { opacity: 1, y: 0, filter: "blur(0px)" }}
        transition={{ duration: reduced ? 0 : 0.7, ease: curve }}>
        <div data-arrive="" className={styles.paper}>
          <div className={styles.line}><span className={styles.label}>Source records</span><span>Sample</span></div>
          <h3>{bank.reference}</h3>
          <div key={example.id}>
            {example.rows.map((row, i) => {
              const Icon = icons[i]
              return (
                <motion.div key={row.source} className={styles.entry}
                  initial={reduced ? false : { opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.07, ease: curve, duration: 0.42 }}>
                  <Icon size={17} strokeWidth={1.5} aria-hidden="true" />{row.source}
                  <strong>{formatCents(row.amountCents)}</strong>
                </motion.div>
              )
            })}
          </div>
          <div className={styles.total}><span>Invoice less payment</span><strong>{formatCents(gap)}</strong></div>
        </div>
        <div data-arrive="" className={styles.panel}>
          <div className={styles.line}>
            <span className={styles.label}>Decision trace</span>
            <span>{ai ? "Simulated AI response" : "No AI call"}</span>
          </div>
          <div className={styles.track} role="group" aria-label="Inspect a decision step">
            <div className={styles.path} aria-hidden="true">
              <motion.div animate={{ scaleX: index / (steps.length - 1) }} transition={{ duration: reduced ? 0 : 0.65, ease: curve }} />
              <motion.span className={styles.packet} animate={{ left: index * 100 / (steps.length - 1) + "%" }}
                transition={{ duration: reduced ? 0 : 0.65, ease: curve }}>{bank.reference}</motion.span>
              <motion.i animate={{ left: index * 100 / (steps.length - 1) + "%" }} transition={{ duration: reduced ? 0 : 0.65, ease: curve }} />
            </div>
            {steps.map(({ name, icon: Icon }, i) => (
              <button type="button" key={name} aria-pressed={index === i} onClick={() => choose(i)}>
                <span>{i < index ? <Check size={18} /> : <Icon size={18} />}</span>{name}
              </button>
            ))}
          </div>
          <div aria-live="polite" aria-atomic="true" className={styles.finding}>
            <motion.div key={example.id + index} initial={reduced ? false : { opacity: 0, y: 9, filter: "blur(6px)" }}
              animate={{ opacity: 1, y: 0, filter: "blur(0px)" }} transition={{ duration: 0.55, ease: curve }}>
              <h3>{current.status}</h3>
              <p>{current.detail}</p>
            </motion.div>
          </div>
          <div className={styles.actions}>
            <span>Step {index + 1} of {steps.length}</span>
            {!reduced && !last && <button type="button" aria-label={running ? "Pause workflow" : "Play workflow"} onClick={() => setPlaying(!running)}>
              {running ? <Pause size={15} /> : <Play size={15} />}
            </button>}
            <button type="button" onClick={() => choose(last ? 0 : index + 1)}>
              {last ? <>Start over <RotateCcw size={14} /></> : <>{steps[index + 1].name} <ArrowRight size={15} /></>}
            </button>
          </div>
        </div>
      </motion.div>
    </section>
  )
}
