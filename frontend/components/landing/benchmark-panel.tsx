const bars = [
  { name: "Exact matching baseline", ratio: "4/25", percent: 16 },
  { name: "Deterministic LedgerGuard", ratio: "22/25", percent: 88 },
]

const metrics = [
  ["Allocation precision", "100%", "76/76"],
  ["Allocation recall", "96.20%", "76/79"],
  ["Allocation F1", "98.06%", "152/155"],
  ["Wrongful auto-resolutions", "0", "0/25"],
  ["Unaccounted records", "0", "0"],
]

export function BenchmarkPanel() {
  return (
    <div className="grid gap-4">
      <figure className="rounded-md border border-border bg-card p-4 shadow-sm">
        <figcaption className="text-sm font-medium">Scenario accuracy on the synthetic v1 development dataset</figcaption>
        <svg viewBox="0 0 520 168" role="img" aria-labelledby="bench-title bench-desc" className="mt-4 h-auto w-full">
          <title id="bench-title">Bar chart comparing scenario accuracy</title>
          <desc id="bench-desc">Exact matching baseline is 4 of 25, or 16 percent. Deterministic LedgerGuard is 22 of 25, or 88 percent.</desc>
          {bars.map((bar, index) => {
            const y = 18 + index * 72
            return (
              <g key={bar.name}>
                <text x="0" y={y} fill="currentColor" fontSize="13">
                  {bar.name}
                </text>
                <rect x="0" y={y + 10} width="430" height="16" rx="2" fill="currentColor" opacity="0.12" />
                <rect x="0" y={y + 10} width={(430 * bar.percent) / 100} height="16" rx="2" fill={index === 0 ? "#94A3B8" : "#2563EB"} />
                <text x="440" y={y + 23} fill="currentColor" fontSize="13">
                  {bar.percent}%
                </text>
              </g>
            )
          })}
        </svg>
        <p className="text-sm text-muted-foreground">Fractions: exact matching {bars[0].ratio}, deterministic matcher {bars[1].ratio}. Development split only. Holdout was not used.</p>
      </figure>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {metrics.map(([label, value, ratio]) => (
          <article key={label} className="rounded-md border border-border bg-card px-4 py-3">
            <p className="text-sm text-muted-foreground">{label}</p>
            <p className="num mt-1 text-2xl font-semibold tracking-tight">{value}</p>
            <p className="num text-xs text-muted-foreground">{ratio}</p>
          </article>
        ))}
        <details className="col-span-2 rounded-md border border-border bg-card px-4 py-3 text-sm leading-6 text-muted-foreground sm:col-span-3 lg:col-span-5">
          <summary className="cursor-pointer font-medium text-foreground">Methodology and limits</summary>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            <li>Scores are from the committed synthetic v1 sample and the exact-match reference in eval/baselines. They are not a bank result.</li>
            <li>Fake single-agent and multi-agent runs stayed at 22/25 and did not authorize a new settlement. They are not live Gemini results.</li>
            <li>A live Gemini smoke call and a 10-record comparison did not raise these scores. Cost is unavailable.</li>
            <li>Precision, recall, and F1 describe allocation links. 76/79 is 96.20%. 152/155 is 98.06%.</li>
          </ul>
        </details>
      </div>
    </div>
  )
}
