"use client"

import { useState } from "react"

import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api/client"
import { runChaosExperiment } from "@/lib/api/finance"

export const chaosScenarios = [
  ["rate_limit", "Rate limiting"],
  ["temporary_timeout", "Temporary timeout"],
  ["provider_unavailable", "Provider outage"],
  ["all_providers_unavailable", "All providers unavailable"],
  ["malformed_json", "Malformed response"],
  ["verifier_failure", "Verifier failure"],
  ["interrupted_run", "Interrupted execution"],
  ["checkpoint_corruption", "Checkpoint recovery"],
  ["budget_exhaustion", "Budget exhaustion"],
] as const

export function LabView({ preview = false }: { preview?: boolean }) {
  const workspace = useWorkspace()
  const [scenario, setScenario] = useState<string>(chaosScenarios[0][0])
  const [seed, setSeed] = useState(7)
  const [message, setMessage] = useState<string | null>(null)
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [busy, setBusy] = useState(false)

  async function run() {
    if (preview || !workspace.token || !workspace.workspaceId) {
      setMessage("This screen calls the chaos API. The preview does not invent an experiment result.")
      setResult(null)
      return
    }
    setBusy(true)
    setMessage(null)
    setResult(null)
    try {
      const payload = await runChaosExperiment(workspace.token, workspace.workspaceId, scenario, seed)
      setResult(payload && typeof payload === "object" ? payload as Record<string, unknown> : {})
    } catch (error) {
      if (error instanceof ApiError && (error.status === 404 || error.code === "not_found")) {
        setMessage("Chaos experiments are not enabled on this API. Ordinary reconciliations are unchanged.")
      } else {
        setMessage(error instanceof ApiError ? error.message : "The experiment did not run.")
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <PageHeading title="Resilience Lab" description="Experiments use the approved synthetic catalog and a fake provider. They do not inject faults into workspace books. A fake-provider result is not live independent-provider failover." />
      <div className="grid items-start gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <form className="space-y-3 rounded-md border border-border bg-card p-4" onSubmit={(event) => { event.preventDefault(); void run() }}>
          <label className="block text-sm font-medium" htmlFor="scenario">Fault scenario</label>
          <select id="scenario" className="h-10 w-full rounded-md border border-input px-2 text-sm" value={scenario} onChange={(event) => setScenario(event.target.value)}>
            {chaosScenarios.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
          <label className="block text-sm font-medium" htmlFor="seed">Seed</label>
          <input id="seed" className="h-10 w-full rounded-md border border-input px-3" type="number" min={0} max={1000000} value={seed} onChange={(event) => setSeed(Number(event.target.value))} />
          <p className="text-sm leading-6 text-muted-foreground">Primary provider in these experiments is the local fake provider. A secondary provider is used only when the API is configured with one. The default retry policy is three attempts. The circuit breaker is process-local.</p>
          <Button type="submit" disabled={busy}>Run experiment</Button>
        </form>
        <section className="rounded-md border border-border bg-card p-4 text-sm leading-6">
          <h2 className="text-base font-semibold">Result</h2>
          {message ? <p role="status" className="mt-3">{message}</p> : <p className="mt-3 text-muted-foreground">No experiment has been run in this view.</p>}
          {result ? (
            <dl className="mt-4 grid gap-2 sm:grid-cols-2">
              <div><dt className="text-muted-foreground">Simulated</dt><dd>{String(result.simulated)}</dd></div>
              <div><dt className="text-muted-foreground">Live provider</dt><dd>{String(result.live_provider)}</dd></div>
              <div><dt className="text-muted-foreground">Fake provider</dt><dd>{String(result.fake_provider)}</dd></div>
              <div><dt className="text-muted-foreground">Mode</dt><dd>{String(result.processing_mode ?? "Not returned")}</dd></div>
              <div><dt className="text-muted-foreground">Wrongful automatic</dt><dd>{String(result.wrongful_auto ?? "Not returned")}</dd></div>
              <div><dt className="text-muted-foreground">Integrity violations</dt><dd>{String(result.integrity_violations ?? "Not returned")}</dd></div>
              <div><dt className="text-muted-foreground">Unaccounted</dt><dd>{String(result.unaccounted ?? "Not returned")}</dd></div>
              <div><dt className="text-muted-foreground">Elapsed</dt><dd>{String(result.elapsed_ms ?? "Unavailable")} ms</dd></div>
            </dl>
          ) : null}
        </section>
      </div>
    </div>
  )
}
