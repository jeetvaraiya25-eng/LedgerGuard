"use client"

import { X, Minus, Check, ChevronRight, Pause, Play, RotateCcw, ShieldCheck } from "lucide-react"
import { scenarios, invariants } from "@/lib/landing/resilience"
import { navigateRadios } from "@/lib/landing/radio-navigation"
import { useReplay } from "../use-replay"
import styles from "../evidence.module.css"

export function RecoveryTrace() {
  const { ref, ...replay } = useReplay(scenarios.map((s) => s.steps.length), 1850)
  const scenario = scenarios[replay.item]
  const active = scenario.steps[replay.step]
  const label = replay.all ? "Play all scenarios" : replay.paused ? "Play" : "Pause"

  return (
    <section id="resilience" aria-labelledby="resilience-title" className={styles.light}>
      <div className={styles.wrap}>
        <div data-arrive="" className={styles.head}>
          <div>
            <p className={styles.kicker}>Resilience lab</p>
            <h2 id="resilience-title"><span>When AI</span> goes offline.</h2>
          </div>
          <p>Choose a simulated failure. Watch the system retry, switch providers or continue with rules alone.</p>
        </div>
        <div className={styles.console}>
          <div data-arrive="" className={styles.selector} role="radiogroup" aria-label="Illustrative fault scenarios" onKeyDown={navigateRadios}>
            {scenarios.map((item, i) => (
              <button key={item.id} type="button" role="radio" tabIndex={replay.item === i ? 0 : -1} aria-checked={replay.item === i} onClick={() => replay.select(i)}>
                <small>0{i + 1}</small>{item.label}<ChevronRight size={16} />
              </button>
            ))}
          </div>
          <div data-arrive="" className={styles.stage} ref={ref}>
            <div className={styles.bar}>
              <span className={styles.kicker}>Recovery trace</span>
              <span className={styles.counter}>{replay.step + 1} / {scenario.steps.length}</span>
              {!replay.reduced && <>
                <button type="button" aria-label={label} title={label} onClick={replay.toggle}>
                  {replay.all || replay.paused ? <Play size={15} /> : <Pause size={15} />}
                </button>
                <button type="button" aria-label={`Replay ${scenario.label}`} onClick={() => replay.select(replay.item)}><RotateCcw size={15} /></button>
              </>}
            </div>
            <ol className={styles.events} key={scenario.id}>
              {scenario.steps.map((event, i) => (
                <li key={i} data-complete={i < replay.step}>
                  <button type="button" aria-pressed={i === replay.step} data-past={i < replay.step}
                    onClick={() => replay.seek(i)} disabled={replay.reduced}>
                    <span>{event.at === "gate" ? <ShieldCheck size={16} /> : i >= replay.step ? i + 1 :
                      event.puck === "failed" ? <X size={14} /> : event.arc ? <Minus size={14} /> : <Check size={13} />}</span>
                    {event.title}

                  </button>
                  {replay.reduced && <p>{event.text}</p>}
                </li>
              ))}
            </ol>
            {!replay.reduced && <p className={styles.explain} aria-live="polite" key={scenario.id + replay.step}>{active.text}</p>}
          </div>
        </div>
        <div data-arrive="" className={styles.result} key={scenario.id}>
          <div><p className={styles.kicker}>Recorded outcome</p><strong>{scenario.mode === "NORMAL" ? "Normal operation" : scenario.mode === "SECONDARY_PROVIDER" ? "Backup provider" : "Rules only"}</strong></div>
          <p>{scenario.mode === "DETERMINISTIC_ONLY" ? "Unresolved items go to a reviewer." : "The integrity checks still apply to every proposal."}</p>
        </div>
        <dl data-arrive="" className={styles.stats}>{invariants.map((f) => <div key={f.label}><dt>{f.label}</dt><dd>{f.value}</dd></div>)}</dl>
        <p className={styles.source}>Results across the 100-record sample. All provider failures are simulated.</p>
      </div>
    </section>
  )
}
