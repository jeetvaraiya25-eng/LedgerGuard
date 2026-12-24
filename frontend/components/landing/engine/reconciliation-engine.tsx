"use client"

import { motion, useInView, type Variants } from "motion/react"
import { useCallback, useEffect, useImperativeHandle, type Ref, useLayoutEffect, useMemo, useRef, useState } from "react"

import { formatCents } from "@/lib/formatters/money"
import { engineCases, shortfallGapCents, type EngineCase, type EngineRecord } from "@/lib/landing/engine-cases"
import { usePrefersReducedMotion } from "@/lib/landing/use-reduced-motion"
import { cn } from "@/lib/utils"

import { geometry, type Geometry } from "./geometry"
import styles from "./engine.module.css"
import {
  copyVariants,
  engineVariants,
  fieldVariants,
  headVariants,
  lineVariants,
  titleGroupVariants,
  asideGroupVariants,
  useSectionMotion,
  type RevealState,
} from "./use-section-motion"

const CASE_MS = 3200

const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x)
const seg = (t: number, a: number, b: number) => clamp01((t - a) / (b - a))
const easeOut = (x: number) => 1 - Math.pow(1 - clamp01(x), 3)
const easeInOut = (x: number) => {
  const v = clamp01(x)
  return v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2
}

const sourceName: Record<EngineRecord["source"], string> = { bank: "Bank statement", ledger: "Ledger", invoices: "Invoice" }
const rails = [
  { label: "Bank statement" },
  { label: "Ledger" },
  { label: "Invoices" },
]
const railIndex = (source: EngineRecord["source"]) => (source === "bank" ? 0 : source === "ledger" ? 1 : 2)

type Mode = "wide" | "narrow"

/**
 * Three synthetic v1 cases pass through the matcher: records ride in on their source rails,
 * stay visible as the trace travels through the engine, and the decision leaves on
 * one of two exits. A selected case plays once and holds its verdict.
 */
export type ReplayHandle = { show: (index: number) => void; restart: () => void }

export function ReconciliationEngine({ ref }: { ref: Ref<ReplayHandle> }) {
  const reduced = usePrefersReducedMotion()
  const sectionRef = useRef<HTMLElement>(null)
  const [paused, setPaused] = useState(false)
  const [finished, setFinished] = useState(false)
  const [run, setRun] = useState(0)
  const diagramRef = useRef<HTMLDivElement>(null)
  const [mode, setMode] = useState<Mode>("wide")
  const [geo, setGeo] = useState<Geometry | null>(null)
  const [selected, setSelected] = useState(0)
  const headRef = useRef<HTMLDivElement>(null)
  const titleRef = useRef<HTMLDivElement>(null)
  const asideRef = useRef<HTMLDivElement>(null)

  // Element refs filled during render and read by `frame`.
  const railRefs = useRef<(SVGPathElement | null)[]>([])
  const traceRefs = useRef<(SVGPathElement | null)[]>([])
  const exitRefs = useRef<Record<"authorized" | "review", SVGPathElement | null>>({ authorized: null, review: null })
  const exitTraceRefs = useRef<Record<"authorized" | "review", SVGPathElement | null>>({ authorized: null, review: null })
  const chipRefs = useRef<Record<string, HTMLDivElement | null>>({})
  const resultRefs = useRef<(HTMLDivElement | null)[]>([])
  const readoutRefs = useRef<(HTMLDivElement | null)[]>([])
  const barRefs = useRef<Record<string, HTMLSpanElement | null>>({})
  const gapRef = useRef<HTMLSpanElement>(null)
  const litRef = useRef<HTMLSpanElement>(null)
  const engineRef = useRef<HTMLDivElement>(null)
  const tabFillRefs = useRef<(HTMLSpanElement | null)[]>([])
  const labelRefs = useRef<(HTMLElement | null)[]>([])
  const stopFractions = useRef<number[]>([0.6, 0.6, 0.6])
  const draw = useRef(0)
  const progress = useRef(0)

  // Layout mode and measured geometry.
  useLayoutEffect(() => {
    const diagram = diagramRef.current
    if (!diagram) return
    const measure = () => {
      const nextMode: Mode = window.innerWidth >= 1024 ? "wide" : "narrow"
      setMode(nextMode)
      const rect = diagram.getBoundingClientRect()
      setGeo((prev) => {
        const height = nextMode === "wide" ? rect.height : 0
        if (prev && prev.mode === nextMode && prev.width === rect.width && (nextMode === "narrow" || prev.height === height)) return prev
        return geometry(rect.width, height, nextMode)
      })
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(diagram)
    window.addEventListener("resize", measure)
    return () => {
      observer.disconnect()
      window.removeEventListener("resize", measure)
    }
  }, [])

  const frame = useCallback(() => {
    if (!geo) return
    const p = progress.current
    const cur = Math.min(2, Math.floor(p * 3))
    const t = p >= 1 ? 1 : p * 3 - cur
    const d = draw.current

    // Rails draw themselves in as the section arrives.
    railRefs.current.forEach((path) => {
      if (!path) return
      const len = path.getTotalLength()
      path.style.strokeDasharray = `${len}`
      path.style.strokeDashoffset = `${len * (1 - easeOut(d))}`
    })
    for (const key of ["authorized", "review"] as const) {
      const path = exitRefs.current[key]
      if (!path) continue
      const len = path.getTotalLength()
      path.style.strokeDasharray = `${len}`
      path.style.strokeDashoffset = `${len * (1 - easeOut(seg(d, 0.35, 1)))}`
    }
    labelRefs.current.forEach((el, i) => {
      if (el) el.style.opacity = `${easeOut(seg(d, 0.3 + i * 0.08, 0.7 + i * 0.08))}`
    })

    const active = (c: number) => c === cur && d > 0.98
    const live = engineCases[cur]
    for (const key of ["authorized", "review"] as const) {
      const trace = exitTraceRefs.current[key]
      if (trace && (live.outcome !== key || d <= 0.98)) trace.style.opacity = "0"
    }
    if (d <= 0.98) traceRefs.current.forEach((trace) => trace && (trace.style.opacity = "0"))

    engineCases.forEach((item, c) => {
      // Inbound records.
      let invoiceSeen = 0
      item.records.forEach((record, k) => {
        const el = chipRefs.current[`${item.id}-${k}`]
        const rail = railIndex(record.source)
        const path = railRefs.current[rail]
        const trace = traceRefs.current[rail]
        if (!el || !path) return
        const second = record.source === "invoices" && invoiceSeen++ > 0
        if (!active(c)) {
          el.style.opacity = "0"
          return
        }
        const lag = 0.045 * k
        const stopF = stopFractions.current[rail]
        const inbound = easeOut(seg(t, 0.02 + lag, 0.3 + lag))
        const merge = easeInOut(seg(t, 0.4 + lag * 0.4, 0.52 + lag * 0.4))
        const f = inbound * stopF + (1 - stopF) * merge
        const len = path.getTotalLength()
        // Keep the evidence on its rail while the trace carries the match forward.
        const pt = path.getPointAtLength(inbound * stopF * len)
        const offset = second ? geo.stackOffset : 0
        el.style.opacity = String(seg(t, 0.02 + lag, 0.09 + lag))
        el.style.transform = `translate3d(${pt.x}px, ${pt.y + offset}px, 0) translate(-50%, -50%)`
        if (trace && !second) {
          trace.style.strokeDasharray = `${len}`
          trace.style.strokeDashoffset = `${len * (1 - f)}`
          trace.style.opacity = `${1 - seg(t, 0.92, 1)}`
        }
      })

      // Traces of rails this case does not use stay hidden.
      if (active(c)) {
        traceRefs.current.forEach((trace, rail) => {
          if (trace && !item.records.some((r) => railIndex(r.source) === rail)) trace.style.opacity = "0"
        })
      }

      // Decision leaving the engine.
      const result = resultRefs.current[c]
      const exitPath = exitRefs.current[item.outcome]
      const exitTrace = exitTraceRefs.current[item.outcome]
      if (result && exitPath) {
        const len = exitPath.getTotalLength()
        let f = 0
        let opacity = 0
        let scale = 1
        if (active(c)) {
          const tt = t
          f = easeInOut(seg(tt, 0.6, 0.9))
          opacity = seg(tt, 0.58, 0.64)
          scale = 0.7 + 0.3 * easeOut(seg(tt, 0.58, 0.68))
          if (c === cur && exitTrace) {
            exitTrace.style.strokeDasharray = `${len}`
            exitTrace.style.strokeDashoffset = `${len * (1 - f)}`
            exitTrace.style.opacity = `${1 - seg(t, 0.94, 1)}`
          }
        }
        const pt = exitPath.getPointAtLength(f * len)
        result.style.opacity = `${opacity}`
        result.style.transform = `translate3d(${pt.x}px, ${pt.y}px, 0) translate(-50%, -50%) scale(${scale})`
      }

      // Readout under the engine.
      const readout = readoutRefs.current[c]
      if (readout) {
        const on = active(c)
        readout.style.opacity = on ? `${seg(t, 0.42, 0.48)}` : "0"
        readout.style.visibility = on && t > 0.42 ? "visible" : "hidden"
        item.records.forEach((_, k) => {
          const bar = barRefs.current[`${item.id}-${k}`]
          if (bar) bar.style.transform = `scaleX(${on ? easeOut(seg(t, 0.46 + 0.035 * k, 0.6 + 0.035 * k)) : 0})`
        })
        const foot = readout.querySelector<HTMLElement>("[data-foot]")
        if (foot) foot.style.opacity = on ? `${seg(t, 0.6, 0.68)}` : "0"
      }
    })

    // The engine glows while it weighs the current case.
    if (litRef.current) {
      const glow = d > 0.98 ? Math.max(0, 1 - Math.abs(t - 0.54) / 0.11) : 0
      litRef.current.style.opacity = `${glow}`
    }
    if (gapRef.current) {
      const gt = cur === 1 && d > 0.98 ? easeOut(seg(t, 0.55, 0.7)) : 0
      gapRef.current.textContent = formatCents(Math.round((shortfallGapCents * gt) / 100) * 100)
    }
    tabFillRefs.current.forEach((fill, c) => {
      if (!fill) return
      fill.style.transform = `scaleX(${c === cur ? t : 0})`
      const tab = fill.closest("button")
      if (tab) tab.dataset.active = String(c === cur)
    })
  }, [geo])

  // Where each record waits: the point on its rail level with the stop.
  useLayoutEffect(() => {
    if (!geo) return
    railRefs.current.forEach((path, i) => {
      if (!path) return
      const len = path.getTotalLength()
      const stop = geo.stops[i]
      let lo = 0
      let hi = 1
      for (let n = 0; n < 24; n++) {
        const mid = (lo + hi) / 2
        const pt = path.getPointAtLength(mid * len)
        if (pt.x < stop.x) lo = mid
        else hi = mid
      }
      stopFractions.current[i] = hi
    })
    frame()
  }, [geo, frame])

  const sm = useSectionMotion({ sectionRef, headRef, titleRef, asideRef, diagramRef, reduced })
  const diagramVisible = useInView(diagramRef, { amount: 0.18 })
  const sectionVisible = useInView(sectionRef)
  const visible = run > 0 ? sectionVisible : diagramVisible
  const elapsed = useRef(0)

  // Preserve the playhead when paused, off screen, or resizing across layouts.
  useEffect(() => {
    if (!geo) return
    let raf = 0
    let last = performance.now()
    const paint = () => {
      draw.current = reduced ? 1 : clamp01(elapsed.current / 420)
      const time = reduced ? 1 : clamp01((elapsed.current - 420) / CASE_MS)
      progress.current = (selected + time * 0.9999) / engineCases.length
      frame()
    }
    paint()
    if (reduced || paused || !visible || finished) return
    const tick = (now: number) => {
      elapsed.current += Math.min(64, Math.max(0, now - last))
      last = now
      paint()
      if (elapsed.current >= CASE_MS + 420) setFinished(true)
      else raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [geo, selected, run, frame, paused, visible, reduced, finished])

  const goTo = (c: number) => {
    elapsed.current = 0
    setSelected(c)
    setPaused(false)
    setFinished(false)
    setRun((value) => value + 1)
  }

  useImperativeHandle(ref, () => ({ show: goTo, restart: () => goTo(selected) }))

  // Phones and portrait tablets reveal the heading and the description separately; desktop keeps one cascade.
  const ownGroups = mode === "narrow" && !reduced

  const narrowReadoutCase = useMemo(() => engineCases[selected], [selected])

  return (
    <section id="product" ref={sectionRef} aria-labelledby="engine-title" className={styles.section}>
      <div className={styles.stage}>
        <motion.div ref={headRef} className={styles.head} style={{ y: sm.headDrift }}>
          <RevealGroup groupRef={titleRef} state={ownGroups ? sm.title : sm.head} variants={ownGroups ? headVariants : titleGroupVariants}>
            <motion.p className={styles.eyebrow} variants={copyVariants}>
              Reconciliation engine
            </motion.p>
            <h2 id="engine-title" className={styles.title}>
              <MaskLine className={styles.titleQuiet}>Three records.</MaskLine> <MaskLine>One decision.</MaskLine>
            </h2>
          </RevealGroup>
          <RevealGroup
            groupRef={asideRef}
            state={ownGroups ? sm.aside : sm.head}
            variants={ownGroups ? headVariants : asideGroupVariants}
            className={styles.aside}
          >
            <motion.p className={styles.body} variants={copyVariants}>
              Try a short payment or two invoices for the same amount.
            </motion.p>
            <motion.div id="replay" tabIndex={-1} className={styles.tabs} role="group" aria-label="Replay a case" variants={copyVariants}>
              {engineCases.map((item, c) => (
                <button
                  key={item.id}
                  type="button"
                  className={styles.tab}
                  aria-pressed={selected === c}
                  onClick={() => goTo(c)}
                >
                  <span className={styles.tabIndex}>0{c + 1}</span>
                  {item.label}
                  <span className={styles.tabTrack} aria-hidden="true">
                    <span
                      ref={(el) => {
                        tabFillRefs.current[c] = el
                      }}
                      className={styles.tabFill}
                    />
                  </span>
                </button>
              ))}
            </motion.div>
            <motion.div variants={copyVariants} className={styles.verdict}>
              <span aria-live="polite">{engineCases[selected].result.reference} · {engineCases[selected].result.note}</span>
              {!reduced && (
                <button type="button" onClick={() => finished ? goTo(selected) : setPaused(!paused)}>
                  {finished ? "Replay case" : paused ? "Resume case" : "Pause case"}
                </button>
              )}
            </motion.div>
          </RevealGroup>
        </motion.div>

        <ol className="sr-only">
          {engineCases.map((item) => (
            <li key={item.id}>
              {item.label}: {item.summary}
            </li>
          ))}
        </ol>

        <div
          ref={diagramRef}
          className={cn(
            styles.diagram,
            geo?.mode === "narrow" && styles.diagramNarrow,
            mode === "wide" && styles.diagramStatic,
          )}
          aria-hidden="true"
          style={geo?.mode === "narrow" ? { height: geo.height } : undefined}
        >
          {geo ? (
            <>
              <motion.div className={styles.layer} style={{ y: sm.fieldDrift }}>
                <motion.div className={styles.layer} variants={fieldVariants} initial="hidden" animate={sm.diagram}>
                  <svg
                    className={styles.svg}
                    width={geo.width}
                    height={geo.height}
                    viewBox={`0 0 ${geo.width} ${geo.height}`}
                  >
                    <defs>
                      <linearGradient id="lg-rail" x1="0" x2="1" y1="0" y2="0">
                        <stop offset="0" stopColor="#0A0A0A" stopOpacity="0" />
                        <stop offset="0.18" stopColor="#0A0A0A" stopOpacity="0.16" />
                        <stop offset="1" stopColor="#0A0A0A" stopOpacity="0.22" />
                      </linearGradient>
                    </defs>
                    {geo.rails.map((d, i) => (
                      <g key={i}>
                        <path
                          ref={(el) => {
                            railRefs.current[i] = el
                          }}
                          d={d}
                          className={styles.rail}
                          stroke={geo.mode === "wide" ? "url(#lg-rail)" : undefined}
                        />
                        <path d={d} className={styles.flow} />
                        <path
                          ref={(el) => {
                            traceRefs.current[i] = el
                          }}
                          d={d}
                          className={styles.trace}
                        />
                      </g>
                    ))}
                    {(["authorized", "review"] as const).map((key) => (
                      <g key={key}>
                        <path
                          ref={(el) => {
                            exitRefs.current[key] = el
                          }}
                          d={geo.exits[key]}
                          className={styles.rail}
                        />
                        <path d={geo.exits[key]} className={styles.flow} />
                        <path
                          ref={(el) => {
                            exitTraceRefs.current[key] = el
                          }}
                          d={geo.exits[key]}
                          className={styles.trace}
                        />
                      </g>
                    ))}
                  </svg>

                  {geo.railLabels.map((pt, i) => (
                    <div
                      key={rails[i].label}
                      ref={(el) => {
                        labelRefs.current[i] = el
                      }}
                      className={styles.railLabel}
                      style={{ left: pt.x, top: pt.y }}
                    >
                      {rails[i].label}
                    </div>
                  ))}

                  {(["authorized", "review"] as const).map((key, i) => {
                    const pt = geo.destinations[key]
                    return (
                      <div
                        key={key}
                        ref={(el) => {
                          labelRefs.current[geo.railLabels.length + i] = el
                        }}
                        className={styles.destLabel}
                        style={{
                          left: pt.x - geo.chip.resultW / 2,
                          top: geo.mode === "narrow" ? pt.y + geo.chip.h / 2 + 14 : pt.y - geo.chip.h / 2 - 46,
                          width: geo.mode === "narrow" ? geo.chip.resultW : undefined,
                        }}
                      >
                        {key === "authorized" ? "Authorized automatically" : "Review queue"}
                      </div>
                    )
                  })}
                </motion.div>
              </motion.div>

              <motion.div
                ref={engineRef}
                className={styles.engine}
                style={{
                  left: geo.engine.cx - geo.engine.w / 2,
                  top: geo.engine.cy - geo.engine.h / 2,
                  width: geo.engine.w,
                  height: geo.engine.h,
                  y: sm.engineDrift,
                }}
              >
                <motion.div className={styles.layer} variants={engineVariants} initial="hidden" animate={sm.diagram}>
                  <div className={styles.decision}>
                    <span ref={litRef} className={styles.scan} />
                    <span>Matching rules</span>
                    <strong>{selected === 2 ? "2 candidates" : formatCents(selected === 1 ? shortfallGapCents : 0)}</strong>
                    <span>{selected === 2 ? "No unique invoice" : selected === 1 ? "Payment shortfall" : "Difference · exact trio"}</span>
                  </div>
                </motion.div>
              </motion.div>

              <motion.div className={styles.layer} style={{ y: sm.fieldDrift }}>
                <motion.div className={styles.layer} variants={fieldVariants} initial="hidden" animate={sm.diagram}>
                  {engineCases.map((item) =>
                    item.records.map((record, k) => (
                      <div
                        key={`${item.id}-${k}`}
                        ref={(el) => {
                          chipRefs.current[`${item.id}-${k}`] = el
                        }}
                        className={styles.chip}
                        style={{ width: geo.chip.w, height: geo.chip.h }}
                      >
                        <span className={styles.chipTop}>
                          <span>{sourceName[record.source]}</span>
                          <span className={styles.chipAmount}>{formatCents(record.amountCents)}</span>
                        </span>
                        <span className={styles.chipRef}>
                          {record.reference} <span>· {record.counterparty}</span>
                        </span>
                      </div>
                    )),
                  )}

                  {engineCases.map((item, c) => (
                    <div
                      key={item.id}
                      ref={(el) => {
                        resultRefs.current[c] = el
                      }}
                      className={cn(styles.chip, styles.result, item.outcome === "review" && styles.resultReview)}
                      style={{ width: geo.chip.resultW, height: geo.chip.h }}
                    >
                      <span className={styles.chipTop}>
                        <span>{item.result.note}</span>
                        <Glyph kind={item.outcome} />
                      </span>
                      <span className={styles.chipRef}>
                        {item.result.reference} <span>· {item.result.counterparty}</span>
                      </span>
                    </div>
                  ))}

                  {geo.mode === "wide" &&
                    engineCases.map((item, c) => (
                      <Readout
                        key={item.id}
                        item={item}
                        style={{ left: geo.readout.cx - geo.readout.w / 2, top: geo.readout.top, width: geo.readout.w }}
                        refEl={(el) => {
                          readoutRefs.current[c] = el
                        }}
                        barRef={(key, el) => {
                          barRefs.current[key] = el
                        }}
                        gapRef={item.id === "shortfall" ? gapRef : undefined}
                      />
                    ))}
                </motion.div>
              </motion.div>
            </>
          ) : null}
        </div>

        {geo?.mode === "narrow" ? (
          <motion.div className={styles.narrowReadout} aria-hidden="true" variants={fieldVariants} initial="hidden" animate={sm.diagram}>
            {engineCases.map((item, c) => (
              <Readout
                key={item.id}
                item={item}
                className={cn(styles.readoutNarrow, narrowReadoutCase.id !== item.id && "hidden")}
                refEl={(el) => {
                  readoutRefs.current[c] = el
                }}
                barRef={(key, el) => {
                  barRefs.current[key] = el
                }}
                gapRef={item.id === "shortfall" ? gapRef : undefined}
              />
            ))}
          </motion.div>
        ) : null}

        <motion.p className={styles.caption} variants={copyVariants} initial="hidden" animate={sm.diagram}>
          Examples use sample records.
        </motion.p>
      </div>
    </section>
  )
}

/**
 * A heading group with its own reveal state. It always carries variants, so its children
 * register with it from the first render whatever the layout turns out to be.
 */
function RevealGroup({
  groupRef,
  state,
  variants,
  className,
  children,
}: {
  groupRef: React.RefObject<HTMLDivElement | null>
  state: RevealState
  variants: Variants
  className?: string
  children: React.ReactNode
}) {
  return (
    <motion.div ref={groupRef} className={className} variants={variants} initial="hidden" animate={state}>
      {children}
    </motion.div>
  )
}

function MaskLine({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <span className={cn(styles.mask, className)}>
      <motion.span className={styles.maskInner} variants={lineVariants}>
        {children}
      </motion.span>
    </span>
  )
}

function Readout({
  item,
  style,
  className,
  refEl,
  barRef,
  gapRef,
}: {
  item: EngineCase
  style?: React.CSSProperties
  className?: string
  refEl: (el: HTMLDivElement | null) => void
  barRef: (key: string, el: HTMLSpanElement | null) => void
  gapRef?: React.RefObject<HTMLSpanElement | null>
}) {
  const max = Math.max(...item.records.map((r) => r.amountCents))
  const label = (record: EngineRecord) =>
    item.id === "ambiguous" && record.source === "invoices" ? record.reference : sourceName[record.source]
  return (
    <div ref={refEl} className={cn(styles.readout, className)} style={style}>
      {item.records.map((record, k) => (
        <div key={k} className={styles.readoutRow}>
          <span className={styles.readoutName}>{label(record)}</span>
          <span className={styles.readoutTrack}>
            <span
              ref={(el) => barRef(`${item.id}-${k}`, el)}
              className={cn(styles.readoutBar, record.source !== "invoices" && styles.readoutBarCash)}
              style={{ width: `${(record.amountCents / max) * 100}%` }}
            />
          </span>
          <span className={styles.readoutValue}>{formatCents(record.amountCents)}</span>
        </div>
      ))}
      <div data-foot className={styles.readoutFoot}>

        {item.id === "exact" ? <span>The amount, reference and date match.</span> : null}
        {item.id === "shortfall" ? (
          <span>
            The payment is <strong ref={gapRef}>{formatCents(shortfallGapCents)}</strong> short. A reviewer decides why.
          </span>
        ) : null}
        {item.id === "ambiguous" ? <span>Neither invoice matches the payment reference.</span> : null}
      </div>
    </div>
  )
}

function Glyph({ kind }: { kind: "authorized" | "review" }) {
  return (
    <span className={styles.glyph} aria-hidden="true">
      {kind === "authorized" ? (
        <svg viewBox="0 0 12 12">
          <path
            d="M2.5 6.3 5 8.6l4.6-5.2"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      ) : (
        <svg viewBox="0 0 12 12">
          <path d="M4 2.5v7M8 2.5v7" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      )}
    </span>
  )
}
