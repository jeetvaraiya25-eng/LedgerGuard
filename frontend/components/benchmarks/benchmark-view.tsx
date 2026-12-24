import { PageHeading } from "@/components/layout/product-shell"
import { liveLimitations, recordedRuns } from "@/lib/benchmarks/recorded"

export function BenchmarkView() {
  return (
    <div>
      <PageHeading title="Benchmarks" description="Synthetic data · Simulated providers · No live Gemini results" />
      <section className="mb-4 rounded-md border bg-card p-5">
        <h2 className="font-semibold mb-4">Scenario accuracy</h2>
        {recordedRuns.map((run) => {
          const [score, total] = run.scenario.split("/").map(Number)
          return (
            <div key={run.id} className="grid grid-cols-[1fr_auto] sm:grid-cols-[15rem_1fr_4rem] items-center gap-2 mb-3 text-sm">
              {run.name}
              <progress aria-label={run.name} className="w-full col-span-2 row-start-2 sm:col-span-1 sm:row-auto" value={score} max={total} />
              <span className="text-right">{run.scenario}</span>
            </div>
          )
        })}
      </section>
      <div className="overflow-x-auto rounded-md border border-border bg-card">
        <table className="ledger-table w-full min-w-[64rem] text-left text-sm">
          <caption className="sr-only">Recorded evaluation results</caption>
          <thead>
            <tr className="border-b border-border text-muted-foreground">
              {["Run", "Provider", "Split", "Scenario", "Coverage", "Precision", "Recall", "F1", "Wrongful", "Integrity", "Unaccounted"].map((heading) => (
                <th key={heading} className="px-3 py-2 font-medium">{heading}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {recordedRuns.map((run) => (
              <tr key={run.id} className="border-b border-border align-top">
                <td data-label="Run" className="px-3 py-3">
                  <p className="font-medium">{run.name}</p>
                  <details className="text-xs mt-1 text-muted-foreground"><summary>Source</summary>{run.source}</details>
                </td>
                <td data-label="Provider" className="px-3 py-3">{run.provider}</td>
                <td data-label="Split" className="px-3 py-3">{run.split}</td>
                <td data-label="Scenario" className="num px-3 py-3">{run.scenario}</td>
                <td data-label="Coverage" className="num px-3 py-3">{run.coverage}</td>
                <td data-label="Precision" className="px-3 py-3">{run.allocationPrecision}</td>
                <td data-label="Recall" className="px-3 py-3">{run.allocationRecall}</td>
                <td data-label="F1" className="px-3 py-3">{run.f1}</td>
                <td data-label="Wrongful" className="num px-3 py-3">{run.wrongful}</td>
                <td data-label="Integrity" className="num px-3 py-3">{run.integrity}</td>
                <td data-label="Unaccounted" className="num px-3 py-3">{run.unaccounted}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details className="mt-4 rounded-md border border-border bg-card p-4">
        <summary>Methodology and limitations</summary>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-6 text-muted-foreground">
          {liveLimitations.map((item) => <li key={item}>{item}</li>)}
        </ul>
      </details>
      <section className="mt-4 overflow-x-auto rounded-md border border-border bg-card">
        <table className="ledger-table w-full min-w-[48rem] text-left text-sm">
          <caption className="sr-only">Provenance, tokens, latency, and escalation for each recorded run</caption>
          <thead>
            <tr className="border-b border-border text-muted-foreground">
              {["Run", "Tokens and latency", "Escalation", "Provenance note"].map((heading) => (
                <th key={heading} className="px-3 py-2 font-medium">{heading}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {recordedRuns.map((run) => (
              <tr key={`${run.id}-note`} className="border-b border-border align-top">
                <td data-label="Run" className="px-3 py-3 font-medium">{run.name}</td>
                <td data-label="Tokens and latency" className="px-3 py-3">{run.tokens}. {run.latency}.</td>
                <td data-label="Escalation" className="px-3 py-3">{run.escalation}</td>
                <td data-label="Provenance note" className="px-3 py-3 text-muted-foreground">{run.limitation}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  )
}
