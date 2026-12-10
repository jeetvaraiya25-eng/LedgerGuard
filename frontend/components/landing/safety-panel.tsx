import { formatCents } from "@/lib/formatters/money"

const checks = [
  ["Independent integrity verification", "A separate deterministic gate, not another language model."],
  ["Exact integer-cent arithmetic", "Amounts stay in cents. The gate does not divide through a floating-point dollar value."],
  ["Duplicate payment protection", "A repeated cash row is not allocated twice."],
  ["Allocation limit enforcement", "A proposal cannot assign more than the source rows support."],
  ["Evidence validation", "The gate reads the records and the explicit evidence, not the narrative."],
  ["Human oversight", "A rejected proposal stays open for a person. Approval is an internal decision, not a payment."],
]

export function SafetyPanel() {
  const invoice = formatCents(10000)
  const cash = formatCents(4000)
  const gap = formatCents(6000)
  return (
    <div className="grid gap-6 lg:grid-cols-[0.9fr_1.1fr] lg:items-start">
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
        {checks.map(([title, detail]) => (
          <li key={title} className="rounded-md border border-border bg-background px-4 py-3">
            <p className="font-medium">{title}</p>
            <p className="mt-1 text-sm leading-6 text-muted-foreground">{detail}</p>
          </li>
        ))}
      </ul>
      <article className="rounded-md border border-border bg-background shadow-sm">
        <header className="border-b border-border px-4 py-3">
          <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">Illustrative example</p>
          <h3 className="mt-1 text-lg font-semibold">A shortfall the gate will not authorize</h3>
        </header>
        <div className="grid gap-px bg-border sm:grid-cols-2">
          <div className="bg-background p-4">
            <p className="text-sm font-medium">Proposed reconciliation</p>
            <dl className="mt-3 space-y-2 text-sm">
              <div className="flex justify-between gap-3"><dt>Invoice INV-204</dt><dd className="num">{invoice}</dd></div>
              <div className="flex justify-between gap-3"><dt>Bank debit</dt><dd className="num">{cash}</dd></div>
              <div className="flex justify-between gap-3"><dt>Ledger credit</dt><dd className="num">{cash}</dd></div>
            </dl>
            <p className="mt-3 text-sm leading-6 text-muted-foreground">The proposal treats the invoice as fully settled. There is no explicit partial-payment evidence.</p>
          </div>
          <div className="bg-background p-4">
            <p className="text-sm font-medium text-[#B91C1C] dark:text-[#F87171]">Integrity gate · rejected</p>
            <dl className="mt-3 space-y-2 text-sm">
              <div className="flex justify-between gap-3"><dt>Cash on the records</dt><dd className="num">{cash}</dd></div>
              <div className="flex justify-between gap-3"><dt>Invoice amount</dt><dd className="num">{invoice}</dd></div>
              <div className="flex justify-between gap-3"><dt>Uncovered gap</dt><dd className="num">{gap}</dd></div>
            </dl>
            <p className="mt-3 text-sm leading-6 text-muted-foreground">The gate keeps the case unresolved. Model agreement would not change that result.</p>
          </div>
        </div>
        <p className="border-t border-border px-4 py-3 text-xs leading-5 text-muted-foreground">
          Illustrative only. Not a customer transaction, a certification, or a guarantee of accuracy.
        </p>
      </article>
    </div>
  )
}
