import { PageHeading } from "@/components/layout/product-shell"
import { liveLimitations, recordedRuns } from "@/lib/benchmarks/recorded"

export function BenchmarkView() {
  return (
    <div>
      <PageHeading title="Benchmarks" description="These figures are copied from committed evaluation artifacts and the project notes. There is no benchmark API. Fake-provider runs are not live Gemini accuracy." />
      <div className="overflow-x-auto rounded-md border border-border bg-card">
        <table className="w-full min-w-[64rem] text-left text-sm">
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
                <td className="px-3 py-3">
                  <p className="font-medium">{run.name}</p>
                  <p className="text-xs text-muted-foreground">{run.source}</p>
                </td>
                <td className="px-3 py-3">{run.provider}</td>
                <td className="px-3 py-3">{run.split}</td>
                <td className="num px-3 py-3">{run.scenario}</td>
                <td className="num px-3 py-3">{run.coverage}</td>
                <td className="px-3 py-3">{run.allocationPrecision}</td>
                <td className="px-3 py-3">{run.allocationRecall}</td>
                <td className="px-3 py-3">{run.f1}</td>
                <td className="num px-3 py-3">{run.wrongful}</td>
                <td className="num px-3 py-3">{run.integrity}</td>
                <td className="num px-3 py-3">{run.unaccounted}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <section className="mt-4 rounded-md border border-border bg-card p-4">
        <h2 className="text-base font-semibold">What these numbers do not show</h2>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-6 text-muted-foreground">
          {liveLimitations.map((item) => <li key={item}>{item}</li>)}
        </ul>
      </section>
      <section className="mt-4 overflow-x-auto rounded-md border border-border bg-card">
        <table className="w-full min-w-[48rem] text-left text-sm">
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
                <td className="px-3 py-3 font-medium">{run.name}</td>
                <td className="px-3 py-3">{run.tokens}. {run.latency}.</td>
                <td className="px-3 py-3">{run.escalation}</td>
                <td className="px-3 py-3 text-muted-foreground">{run.limitation}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  )
}
