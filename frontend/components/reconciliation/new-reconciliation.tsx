"use client"

import { useState } from "react"

import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { EmptyState } from "@/components/shared/empty-state"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { ApiError, resolveApiBaseUrl } from "@/lib/api/client"
import { createDataset, createRun, createSample, listRecords, uploadSource } from "@/lib/api/finance"
import { formatCents } from "@/lib/formatters/money"
import { sourceLabel } from "@/lib/formatters/labels"
import type { FinancialRecord, RowError } from "@/types/finance"

const sources = [
  { id: "bank_statement", label: "Bank statement" },
  { id: "ledger", label: "Accounting ledger" },
  { id: "invoice", label: "Invoices" },
] as const

type Chosen = { source: string; file: File }

export function NewReconciliation({ preview = false }: { preview?: boolean }) {
  const workspace = useWorkspace()
  const [step, setStep] = useState(1)
  const [name, setName] = useState("March demonstration")
  const [datasetId, setDatasetId] = useState<string | null>(null)
  const [files, setFiles] = useState<Chosen[]>([])
  const [errors, setErrors] = useState<RowError[]>([])
  const [records, setRecords] = useState<FinancialRecord[]>([])
  const [limit, setLimit] = useState(0)
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  function addFiles(list: FileList | null, source: string) {
    if (!list) return
    const next = [...files.filter((item) => item.source !== source)]
    for (const file of list) {
      next.push({ source, file })
    }
    setFiles(next)
    setErrors([])
  }

  async function saveDataset(sample: boolean) {
    if (preview || !workspace.token || !workspace.workspaceId) {
      setMessage(preview ? "The preview does not create a dataset." : "A workspace session is required.")
      return
    }
    setBusy(true)
    setMessage(null)
    try {
      const created = sample
        ? await createSample(workspace.token, workspace.workspaceId, name.trim() || "Demonstration books")
        : await createDataset(workspace.token, workspace.workspaceId, name.trim())
      setDatasetId(created.id)
      if (sample) {
        const page = await listRecords(workspace.token, created.id)
        setRecords(page.items)
        setStep(3)
      } else {
        setStep(2)
      }
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : "The dataset was not created.")
    } finally {
      setBusy(false)
    }
  }

  async function submitFiles() {
    if (preview || !workspace.token || !datasetId) return
    setBusy(true)
    setErrors([])
    const found: RowError[] = []
    try {
      for (const item of files) {
        if (!item.file.name.endsWith(".csv") && !item.file.name.endsWith(".json")) {
          found.push({ row: 0, field: "filename", message: `${item.file.name} must be CSV or JSON.` })
          continue
        }
        if (item.file.size > 1_000_000) {
          found.push({ row: 0, field: "file", message: `${item.file.name} is larger than 1 MB.` })
          continue
        }
        const result = await uploadSource(workspace.token, datasetId, item.file, item.source)
        if ("errors" in result) {
          found.push(...result.errors)
        }
      }
      setErrors(found)
      if (found.length === 0) {
        const page = await listRecords(workspace.token, datasetId)
        setRecords(page.items)
        setStep(3)
      }
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : "The upload failed.")
    } finally {
      setBusy(false)
    }
  }

  async function startRun() {
    if (preview || !workspace.token || !datasetId) return
    setBusy(true)
    try {
      const run = await createRun(workspace.token, datasetId, limit)
      setMessage(`Queued ${run.id}. The API returned immediately. Start the worker to process it.`)
      setStep(5)
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : "The run was not queued.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <PageHeading
        title="New reconciliation"
        description="Name a dataset, add CSV or JSON sources, review the rows, then queue a run. PDF, Excel, and OCR are not accepted."
      />
      <ol className="mb-4 flex flex-wrap gap-2 text-sm">
        {["Name", "Upload", "Validate", "Configure", "Queue"].map((label, index) => (
          <li key={label} className={step === index + 1 ? "rounded-md bg-primary px-2 py-1 text-primary-foreground" : "rounded-md bg-muted px-2 py-1"}>
            {index + 1}. {label}
          </li>
        ))}
      </ol>
      {workspace.status === "empty" && !preview ? (
        <EmptyState title="Create a workspace first" description="Settings can create the workspace that will own this dataset." />
      ) : null}
      {message ? <p role="status" className="mb-4 rounded-md border border-border bg-card px-3 py-2 text-sm">{message}</p> : null}
      {step === 1 ? (
        <Card>
          <CardHeader><CardTitle>Dataset</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            <label className="block text-sm font-medium" htmlFor="dataset-name">Name</label>
            <input id="dataset-name" className="h-10 w-full max-w-md rounded-md border border-input bg-background px-3" value={name} onChange={(event) => setName(event.target.value)} />
            <div className="flex flex-wrap gap-2">
              <Button type="button" disabled={busy} onClick={() => void saveDataset(false)}>Continue to upload</Button>
              <Button type="button" variant="outline" disabled={busy} onClick={() => void saveDataset(true)}>Use the demonstration dataset</Button>
            </div>
            <p className="text-sm leading-6 text-muted-foreground">
              The demonstration is six synthetic rows: one exact trio and one shortfall. It does not include evaluation labels.
              Sample files: <a className="underline" href={`${resolveApiBaseUrl()}/samples/bank_statement.csv`}>bank</a>,{" "}
              <a className="underline" href={`${resolveApiBaseUrl()}/samples/ledger.csv`}>ledger</a>,{" "}
              <a className="underline" href={`${resolveApiBaseUrl()}/samples/invoice.csv`}>invoices</a>.
            </p>
          </CardContent>
        </Card>
      ) : null}
      {step === 2 ? (
        <Card>
          <CardHeader><CardTitle>Upload CSV or JSON</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            {sources.map((source) => (
              <div key={source.id} className="rounded-md border border-dashed border-border p-3">
                <label className="text-sm font-medium" htmlFor={source.id}>{source.label}</label>
                <input
                  id={source.id}
                  className="mt-2 block w-full text-sm"
                  type="file"
                  accept=".csv,.json,text/csv,application/json"
                  onChange={(event) => addFiles(event.target.files, source.id)}
                />
              </div>
            ))}
            <ul className="text-sm">
              {files.map((item) => (
                <li key={`${item.source}-${item.file.name}`} className="flex items-center justify-between gap-3 py-1">
                  <span>{sourceLabel(item.source)} · {item.file.name} · {item.file.size.toLocaleString("en-US")} bytes</span>
                  <button type="button" className="text-primary underline" onClick={() => setFiles(files.filter((candidate) => candidate !== item))}>Remove</button>
                </li>
              ))}
            </ul>
            {errors.map((error) => (
              <p key={`${error.row}-${error.field}-${error.message}`} role="alert" className="text-sm text-destructive">
                Row {error.row}, {error.field}: {error.message}
              </p>
            ))}
            <Button type="button" disabled={busy || files.length === 0} onClick={() => void submitFiles()}>Validate files</Button>
          </CardContent>
        </Card>
      ) : null}
      {step >= 3 && step < 5 ? (
        <Card className="mb-4">
          <CardHeader><CardTitle>Record preview</CardTitle></CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full min-w-[40rem] text-left text-sm">
              <caption className="sr-only">Validated source records</caption>
              <thead>
                <tr className="border-b border-border text-muted-foreground">
                  {["Source", "Date", "Counterparty", "Reference", "Amount", "Direction"].map((heading) => <th key={heading} className="py-2 pr-3 font-medium">{heading}</th>)}
                </tr>
              </thead>
              <tbody>
                {records.map((row) => (
                  <tr key={row.record_id} className="border-b border-border">
                    <td className="py-2 pr-3">{sourceLabel(row.source_type)}</td>
                    <td className="py-2 pr-3">{row.booked_on}</td>
                    <td className="max-w-40 truncate py-2 pr-3">{row.counterparty}</td>
                    <td className="py-2 pr-3">{row.reference}</td>
                    <td className="num py-2 pr-3">{formatCents(row.amount_cents, row.currency)}</td>
                    <td className="py-2 pr-3">{row.direction}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      ) : null}
      {step === 3 || step === 4 ? (
        <Card>
          <CardHeader><CardTitle>Run configuration</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <label className="block text-sm font-medium" htmlFor="model-limit">Model call limit</label>
            <input id="model-limit" className="h-10 w-28 rounded-md border border-input px-3" type="number" min={0} max={40} value={limit} onChange={(event) => setLimit(Number(event.target.value))} />
            <p className="text-sm leading-6 text-muted-foreground">Zero skips the model and uses deterministic matching only. The worker still applies the integrity gate.</p>
            <Button type="button" disabled={busy} onClick={() => void startRun()}>Queue reconciliation</Button>
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}
