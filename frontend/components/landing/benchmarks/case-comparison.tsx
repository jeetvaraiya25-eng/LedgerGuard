"use client"

import { useState } from "react"
import { Check, Minus } from "lucide-react"
import { benchCases, figures, misses, modes, type Mode } from "@/lib/landing/benchmarks"
import { navigateRadios } from "@/lib/landing/radio-navigation"
import styles from "../evidence.module.css"

export function CaseComparison() {
  const [mode, setMode] = useState<Mode>("rules")
  const [selected, select] = useState(benchCases.findIndex((item) => !item.rules))
  const current = modes.find((item) => item.id === mode)!
  const active = benchCases[selected]
  const miss = misses.find((item) => item.type === active.type)
  const correct = active[mode]

  return (
    <section id="benchmarks" aria-labelledby="benchmarks-title" className={styles.light}>
      <div className={styles.wrap}>
        <div data-arrive="" className={styles.head}>
          <div>
            <p className={styles.kicker}>Benchmarks</p>
            <h2 id="benchmarks-title"><span>How the rules</span> compare.</h2>
          </div>
          <p>Select a case to compare both methods on the same 100 sample records.</p>
        </div>
        <div className={styles.report}>
          <div data-arrive="" className={styles.summary}>
            <div className={styles.switcher} role="radiogroup" aria-label="Compare scorers" onKeyDown={navigateRadios}>
              {modes.map((item) => (
                <button type="button" role="radio" key={item.id} aria-checked={mode === item.id} tabIndex={mode === item.id ? 0 : -1} onClick={() => setMode(item.id)}>{item.name}</button>
              ))}
            </div>
            <div className={styles.score} aria-hidden="true"><span key={mode}>{current.correct}</span><small>/25</small></div>
            <p className={styles.kicker}>Cases scored correctly</p>
            <div className={styles.meter} aria-hidden="true">
              {benchCases.map((_, i) => <span key={i} data-on={i < current.correct} style={{ transitionDelay: `${i * 14}ms` }} />)}
            </div>
            <p className={styles.description} aria-live="polite"><strong>{current.name}, {current.score}.</strong> {current.note}</p>
            <div className={styles.shortcuts}>
              <p>Three missed cases</p>
              {misses.map((item) => <button key={item.type} type="button" onClick={() => {
                setMode("rules")
                select(benchCases.findIndex((c) => c.type === item.type))
              }}>{item.label}</button>)}
            </div>
          </div>
          <div data-arrive="" className={styles.matrix}>
            <div className={styles.legend}><span><Check size={15} /> Correct</span><span><Minus size={15} /> Miss</span></div>
            <div data-stagger="" className={styles.cells} role="group" aria-label="Inspect synthetic cases">
              {benchCases.map((item, i) => (
                <button key={i} type="button" aria-pressed={i === selected} data-correct={item[mode]}
                  aria-label={`Case ${i + 1}, ${item.label}, ${item[mode] ? "correct" : "miss"}`}
                  style={{ transitionDelay: `${i * 12}ms` }} onClick={() => select(i)}>
                  {String(i + 1).padStart(2, "0")}
                  {item[mode] ? <Check size={15} /> : <Minus size={15} />}
                </button>
              ))}
            </div>
            <div aria-live="polite" className={styles.detail}>
              <div key={mode + selected}>
                <h3>{active.label} <small>{correct ? "Correct" : "Miss"}</small></h3>
                <p>{mode === "rules" && miss ? miss.outcome : correct
                  ? "The decision matched the expected outcome."
                  : "Exact matching sent this case to review."}</p>
                <p>Reference · {active.exact ? "Correct" : "Miss"}　 Rules · {active.rules ? "Correct" : "Miss"}</p>
              </div>
            </div>
          </div>
        </div>

        <p className={styles.caption}>Allocation results · LedgerGuard rules</p>
        <dl data-arrive="" className={styles.stats}>{figures.map((f) => <div key={f.label}><dt>{f.label}</dt><dd>{f.value}<small>{f.ratio}</small></dd></div>)}</dl>
        <p className={styles.source}>Synthetic benchmark · No model calls or bank data.</p>
      </div>
    </section>
  )
}
