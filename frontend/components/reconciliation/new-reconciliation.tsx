"use client"

import Link from "next/link"
import { useState } from "react"

import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { ApiError, resolveApiBaseUrl } from "@/lib/api/client"
import { createDataset, createRun, createSample, getRunNotice, listRecords, uploadSource } from "@/lib/api/finance"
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
  const [queuedId, setQueuedId] = useState("")
  const [step, setStep] = useState(1)
  const [name, setName] = useState("March demonstration")
  const [datasetId, setDatasetId] = useState<string | null>(null)
  const [files, setFiles] = useState<Chosen[]>([])
  const [errors, setErrors] = useState<RowError[]>([])
  const [records, setRecords] = useState<FinancialRecord[]>([])
  const [requestId, setRequestId] = useState<string>()
  const [limit, setLimit] = useState(0)
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [freshNotices, setFreshNotices] = useState<string[]>([])
  const [confirmFresh, setConfirmFresh] = useState(false)

  function addFiles(list: FileList | null, source: string) {
    if (!list) return
    const next = [...files.filter((item) => item.source !== source)]
    for (const file of list) {
      next.push({ source, file })
    }
    if (next.length > 3 || next.reduce((sum, item) => sum + item.file.size, 0) > 3_000_000) {
      setMessage("Select one file per source, up to 3 MB total.")
      return
    }
    setMessage(null)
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
      setRequestId(crypto.randomUUID())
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
        } else {
          setFiles(current => current.filter(file => file !== item))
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
      const notice = await getRunNotice(workspace.token, datasetId)
      if (notice.requires_fresh_reconciliation_confirmation && !confirmFresh) {
        setFreshNotices(notice.notices)
        setMessage("Confirm that this is a fresh reconciliation before queueing the run.")
        return
      }
      const run = await createRun(workspace.token, datasetId, limit, requestId, notice.requires_fresh_reconciliation_confirmation)
      setQueuedId(run.id)
      setMessage(run.reused ? "This reconciliation already exists. Open the existing run." : "Reconciliation queued.")
      setStep(4)
    } catch (error) {
      if (error instanceof ApiError && error.status === 409 && workspace.token && datasetId) {
        try {
          const latest = await getRunNotice(workspace.token, datasetId)
          if (latest.requires_fresh_reconciliation_confirmation) {
            setFreshNotices(latest.notices)
            setConfirmFresh(false)
            setMessage("Confirm that this is a fresh reconciliation before queueing the run.")
            return
          }
        } catch {
          setMessage(error.message)
          return
        }
      }
      const cold = error instanceof ApiError && (error.code === "timeout" || error.code === "unavailable" || error.code === "database_unavailable")
      setMessage(
        cold
          ? "The service did not confirm the queue request. The run is not complete. Retry uses the same request, so it will not create a second reconciliation."
          : error instanceof ApiError
            ? error.message
            : "The run was not queued.",
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <PageHeading
        title="New reconciliation" description="CSV and JSON files only."
      />
      <ol className="steps mb-5 grid grid-cols-4 gap-1 text-sm">
        {["Dataset", "Upload", "Configure", "Queued"].map((label, index) => (
          <li key={label} aria-current={step === index + 1 ? "step" : undefined} className={step === index + 1 ? "rounded-md bg-primary px-2 py-1 text-primary-foreground" : "rounded-md bg-muted px-2 py-1"}>
            <span>0{index + 1}</span>{label}
          </li>
        ))}
      </ol>
      {message ? <p role="status" className="mb-4 rounded-md border border-border bg-card px-3 py-2 text-sm">{message}</p> : null}
      {queuedId && <Link className="underline" href={`/app/runs/${queuedId}`}>View reconciliation →</Link>}
      {step === 1 ? (
        <Card>
          <CardHeader><CardTitle>Dataset</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            <label className="block text-sm font-medium" htmlFor="dataset-name">Name</label>
            <input id="dataset-name" className="h-10 w-full max-w-md rounded-md border border-input bg-background px-3" value={name} onChange={(event) => setName(event.target.value)} />
            <div className="flex flex-wrap gap-2">
              <Button type="button" disabled={busy} onClick={() => void saveDataset(false)}>Continue to upload</Button>
              <Button type="button" variant="outline" disabled={busy} onClick={() => void saveDataset(true)}>Use sample data</Button>
            </div>
            <p className="text-sm leading-6 text-muted-foreground">
              Workspace currency: {workspace.workspaceCurrency ?? "USD"}. Uploaded records must use this currency. Existing records are not converted.
            </p>
            <p className="text-sm leading-6 text-muted-foreground">
              Six sample rows, one match and one shortfall.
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
            <p className="text-sm leading-6 text-muted-foreground">
              This dataset uses {workspace.workspaceCurrency ?? "USD"}. Currency may be omitted and will inherit the workspace currency. An explicit code that does not match is rejected.
            </p>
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
      {step === 3 ? (
        <Card className="mb-4">
          <CardHeader><CardTitle>Record preview</CardTitle></CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="ledger-table w-full min-w-[40rem] text-left text-sm">
              <caption className="sr-only">Validated source records</caption>
              <thead>
                <tr className="border-b border-border text-muted-foreground">
                  {["Source", "Date", "Counterparty", "Reference", "Amount", "Direction"].map((heading) => <th key={heading} className="py-2 pr-3 font-medium">{heading}</th>)}
                </tr>
              </thead>
              <tbody>
                {records.map((row) => (
                  <tr key={row.record_id} className="border-b border-border">
                    <td data-label="Source" className="py-2 pr-3">{sourceLabel(row.source_type)}</td>
                    <td data-label="Date" className="py-2 pr-3">{row.booked_on}</td>
                    <td data-label="Counterparty" className="max-w-40 truncate py-2 pr-3">{row.counterparty}</td>
                    <td data-label="Reference" className="py-2 pr-3">{row.reference}</td>
                    <td data-label="Amount" className="num py-2 pr-3">{formatCents(row.amount_cents, row.currency)}</td>
                    <td data-label="Direction" className="py-2 pr-3">{row.direction}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      ) : null}
      {step === 3 ? (
        <Card>
          <CardHeader><CardTitle>Run configuration</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <label className="block text-sm font-medium" htmlFor="model-limit">Model call limit</label>
            <input id="model-limit" className="h-10 w-28 rounded-md border border-input px-3" type="number" min={0} max={8} value={limit} onChange={(event) => setLimit(Math.min(8, Math.max(0, Math.floor(Number(event.target.value)))))} />
            <p className="text-sm leading-6 text-muted-foreground">Set 0 for rules only. Integrity checks always run.</p>
            {freshNotices.length > 0 ? (
              <div className="space-y-2 rounded-md border border-border p-3 text-sm leading-6">
                {freshNotices.map((item) => <p key={item}>{item}</p>)}
                <label className="flex items-start gap-2">
                  <input type="checkbox" checked={confirmFresh} onChange={(event) => setConfirmFresh(event.target.checked)} />
                  <span>I understand this is a fresh reconciliation and previous authorizations will not be carried forward.</span>
                </label>
              </div>
            ) : null}
            <Button type="button" disabled={busy || (freshNotices.length > 0 && !confirmFresh)} onClick={() => void startRun()}>Queue reconciliation</Button>
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}
