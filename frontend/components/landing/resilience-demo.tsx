"use client"

import { useState } from "react"

const scenarios = [
  {
    id: "timeout",
    label: "Provider timeout",
    steps: [
      ["Failure detected", "The model call passes the local deadline and returns no usable answer."],
      ["Retry attempted", "The same request is tried again inside the attempt budget."],
      ["Fallback selected", "If the retry still fails, the run continues with deterministic matching."],
      ["Integrity preserved", "Restored or fallback allocations are checked again. Authorized decisions stay authorized."],
    ],
    recorded:
      "Fake-provider fixture, seed 7: a temporary timeout completed in NORMAL mode after one retry (1.038 ms). A permanent timeout finished DETERMINISTIC_ONLY. Wrongful automatic resolutions stayed 0.",
  },
  {
    id: "rate-limit",
    label: "Rate limit",
    steps: [
      ["Failure detected", "The provider responds that the call is rate limited."],
      ["Retry attempted", "A later attempt is made. The recorded fixture needed one retry."],
      ["Integrity preserved", "The financial result is not relaxed to get past the limit. Unsupported cases stay unresolved."],
    ],
    recorded:
      "Synthetic v1 development sample, seed 7: rate limiting completed in NORMAL mode in 3.750 ms. Scenario accuracy stayed 22/25. Wrongful automatic resolutions stayed 0.",
  },
  {
    id: "outage",
    label: "Primary provider outage",
    steps: [
      ["Failure detected", "The primary provider does not answer."],
      ["Fallback selected", "The recorded run moved to a secondary fake provider. That is not a live independent service."],
      ["Integrity preserved", "Failover does not skip the gate. Previously authorized decisions stay protected."],
    ],
    recorded:
      "Synthetic v1, seed 7: mode SECONDARY_PROVIDER, 20 failovers, 3.816 ms. Accuracy stayed 22/25. This simulated failover is not a verified live second provider.",
  },
  {
    id: "all-down",
    label: "All providers unavailable",
    steps: [
      ["Failure detected", "Neither provider returns a usable answer."],
      ["Fallback selected", "The run continues as deterministic matching only. No settlement is invented to fill the gap."],
      ["Integrity preserved", "Cases the rules cannot prove remain unresolved for a person."],
    ],
    recorded:
      "Synthetic v1, seed 7: mode DETERMINISTIC_ONLY, 3.291 ms. Accuracy stayed 22/25. Unaccounted records stayed 0.",
  },
  {
    id: "interrupted",
    label: "Interrupted execution",
    steps: [
      ["Failure detected", "The worker stops before the batch finishes."],
      ["Checkpoint restored", "Processing resumes from the last valid checkpoint, not from a partial write."],
      ["Integrity preserved", "Restored allocations go through the gate again. A corrupted checkpoint is rejected."],
    ],
    recorded:
      "Synthetic v1, seed 7: interrupted execution completed in NORMAL mode in 7.380 ms. Accuracy stayed 22/25. Wrongful automatic resolutions stayed 0.",
  },
] as const

export function ResilienceDemo() {
  const [active, setActive] = useState<(typeof scenarios)[number]["id"]>("timeout")
  const scenario = scenarios.find((item) => item.id === active) ?? scenarios[0]

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[16rem_minmax(0,1fr)]">
      <div role="radiogroup" aria-label="Illustrative fault scenarios" className="grid gap-2">
        {scenarios.map((item) => {
          const selected = item.id === scenario.id
          return (
            <button
              key={item.id}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => setActive(item.id)}
              className={`rounded-md border px-3 py-2 text-left text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring ${
                selected ? "border-primary bg-accent text-accent-foreground" : "border-border bg-card text-foreground hover:bg-muted"
              }`}
            >
              {item.label}
            </button>
          )
        })}
      </div>
      <div className="rounded-md border border-border bg-card p-4 shadow-sm" aria-live="polite">
        <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Local illustrative simulation</p>
        <h3 className="mt-1 text-lg font-semibold">{scenario.label}</h3>
        <p className="mt-1 text-sm text-muted-foreground">No provider request is sent from this page. Faults are not injected into a financial workload.</p>
        <ol className="mt-4 space-y-3" key={scenario.id}>
          {scenario.steps.map(([title, detail], index) => (
            <li key={title} className="lg-step flex gap-3" style={{ animationDelay: `${index * 70}ms` }}>
              <span className="num mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-md bg-primary text-xs font-semibold text-primary-foreground">
                {index + 1}
              </span>
              <div>
                <p className="font-medium">{title}</p>
                <p className="text-sm leading-6 text-muted-foreground">{detail}</p>
              </div>
            </li>
          ))}
        </ol>
        <p className="mt-4 border-t border-border pt-3 text-sm leading-6 text-muted-foreground">
          <span className="font-medium text-foreground">Recorded result. </span>
          {scenario.recorded}
        </p>
      </div>
    </div>
  )
}
