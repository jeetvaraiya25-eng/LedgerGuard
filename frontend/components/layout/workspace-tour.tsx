"use client"

import { useRef, useState } from "react"
import { createPortal } from "react-dom"
import Link from "next/link"
import { FilePlus2, ListChecks, ClipboardCheck, Compass } from "lucide-react"

const steps = [
  { title: "Bring in your records", icon: FilePlus2, body: "Start with sample data or upload bank statements, ledger entries and invoices as CSV or JSON.", path: "/new", action: "New reconciliation" },
  { title: "Check the matches", icon: ListChecks, body: "Open a run to compare source records and see which payments matched automatically.", path: "/runs", action: "Reconciliations" },
  { title: "Review exceptions", icon: ClipboardCheck, body: "Inspect the evidence for a flagged payment before you approve or reject it. Your decision appears in the audit log.", path: "/reviews", action: "Review queue" },
]

export function WorkspaceTour({ base, menu = false }: { base: string; menu?: boolean }) {
  const dialog = useRef<HTMLDialogElement | null>(null)
  const [root, setRoot] = useState<Element | null>(null)
  const [index, setIndex] = useState(0)
  const { title, icon: Icon, body, path, action } = steps[index]
  return (
    <>
      <button type="button" className="inline-flex min-h-11 items-center gap-2 px-3 text-sm" onClick={event => {
        const details = event.currentTarget.closest("details")
        if (details) {
          details.open = false
          details.querySelector("summary")?.focus()
        }
        setIndex(0)
        setRoot(event.currentTarget.closest(".workspace"))
      }}>
        <Compass size={16} />{menu ? "Workspace tour" : "Take a tour"}
      </button>
      {root && createPortal(<dialog ref={element => { dialog.current = element; if (element && !element.open) element.showModal() }} onClose={() => setRoot(null)} aria-label="Workspace tour" className="workspace-tour">
        <div className="flex items-center justify-between">
          <Icon size={24} aria-hidden="true" />
          <span className="text-sm text-muted-foreground">{index + 1} of {steps.length}</span>
          <button type="button" onClick={() => dialog.current?.close()}>Close</button>
        </div>
        <div aria-live="polite" aria-atomic="true">
          <h2 className="mt-5 text-2xl font-semibold tracking-tight">{title}</h2>
          <p className="my-3 text-sm leading-6 text-muted-foreground">{body}</p>
          <Link href={base + path} prefetch={false} onClick={() => setRoot(null)} className="text-sm font-medium underline underline-offset-4">{action}</Link>
        </div>
        <div className="mt-6 flex justify-between border-t pt-3">
          <button type="button" disabled={!index} onClick={() => setIndex(index - 1)}>Back</button>
          <button type="button" className="bg-primary text-primary-foreground" onClick={() => index === steps.length - 1 ? dialog.current?.close() : setIndex(index + 1)}>
            {index === steps.length - 1 ? "Done" : "Next"}
          </button>
        </div>
      </dialog>, root)}
    </>
  )
}
