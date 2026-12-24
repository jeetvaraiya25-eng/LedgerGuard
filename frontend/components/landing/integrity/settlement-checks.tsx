"use client"

import { Check, Minus, Pause, Play, RotateCcw, X } from "lucide-react"
import { formatCents } from "@/lib/formatters/money"
import { checks, integrityCases } from "@/lib/landing/integrity"
import { useReplay } from "../use-replay"
import styles from "../evidence.module.css"

const lengths = integrityCases.map((item) => item.failAt ? checks.findIndex((check) => check.id === item.failAt) + 2 : checks.length + 1)

export function SettlementChecks() {
  const { ref, ...replay } = useReplay(lengths, 1050)
  const item = integrityCases[replay.item]
  const label = replay.all ? "Play all cases" : replay.paused ? "Play" : "Pause"
  const active = checks[replay.step]

  return (
    <section id="safety" aria-labelledby="integrity-title" className={styles.light}>
      <div className={styles.wrap}>
        <div data-arrive="" className={styles.head}>
          <div>
            <p className={styles.kicker}>Financial integrity</p>
            <h2 id="integrity-title"><span>What stops</span> a bad match?</h2>
          </div>
          <p>One failed check blocks a match, even when both agents agree.</p>
        </div>
        <div className="sr-only">
          <ol>{checks.map((k) => <li key={k.id}>{k.index} {k.name}: {k.method}</li>)}</ol>
          <ul>{integrityCases.map((c) => <li key={c.id}>{c.label}: {c.chip}. {c.result.text} {c.source}</li>)}</ul>
        </div>
        <div data-arrive="" className={styles.cases} role="group" aria-label="Show a case">
          {integrityCases.map((c, i) => <button key={c.id} type="button" aria-pressed={i === replay.item} onClick={() => replay.select(i)}>{c.label}</button>)}
        </div>
        <div className={styles.audit} ref={ref}>
          <div data-arrive="" className={styles.slip} key={item.id}>
            <div className={styles.bar}><span className={styles.kicker}>Settlement check</span><small>integrity-v1</small></div>
            <h3>{item.chip}</h3>
            <p>{item.proposer}</p>
            <dl>{item.rows.map((r, i) => <div key={i}><dt>{r.source}<small>{r.reference}</small></dt><dd>{formatCents(r.amountCents)}</dd></div>)}</dl>
            <p className={styles.source}>{item.id === "rule" ? "Sample match" : "Example proposal"}</p>
          </div>
          <div data-arrive="" className={styles.checks}>
            <div className={styles.bar}>
              <span className={styles.kicker}>Verification log</span>
              {!replay.reduced && <>
                <button type="button" aria-label={label} onClick={replay.toggle}>{replay.all || replay.paused ? <Play size={15} /> : <Pause size={15} />}</button>
                <button type="button" aria-label={`Replay ${item.label}`} onClick={() => replay.select(replay.item)}><RotateCcw size={15} /></button>
              </>}
            </div>
            {checks.map((check, i) => {
              const failed = replay.end && item.failAt === check.id
              const checking = !replay.end && i === replay.step
              const passed = i < replay.step && !failed
              return (
                <div className={styles.check} key={check.id} data-active={checking || failed}>
                  <small>{check.index}</small>{check.name}
                  <span>{failed ? "Blocked" : passed ? "Passed" : checking ? "Checking" : replay.end ? "Skipped" : "Pending"}</span>
                  {failed ? <X size={16} /> : passed ? <Check size={16} /> : <Minus size={16} />}
                </div>
              )
            })}
            <div aria-live="polite" className={styles.verdict} key={item.id + replay.step}>
              <strong>{replay.end ? item.result.title : active.method}</strong>
              {replay.end && <p>{item.result.text}</p>}
              {replay.end && item.code && <code className={styles.reason}>{item.code}</code>}
            </div>
          </div>
        </div>

      </div>
    </section>
  )
}
