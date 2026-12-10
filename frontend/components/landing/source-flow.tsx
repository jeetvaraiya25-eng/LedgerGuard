import { ArrowDown, FileText, Landmark, ScrollText } from "lucide-react"

import { formatCents } from "@/lib/formatters/money"

const sources = [
  {
    title: "Bank statements",
    icon: Landmark,
    rows: [
      ["Northwind Supplies", formatCents(5000), "Debit"],
      ["Harbor Paper", formatCents(4000), "Debit"],
    ],
  },
  {
    title: "Accounting ledgers",
    icon: ScrollText,
    rows: [
      ["Northwind Supplies", formatCents(5000), "Credit"],
      ["Harbor Paper", formatCents(4000), "Credit"],
    ],
  },
  {
    title: "Invoices",
    icon: FileText,
    rows: [
      ["INV-100", formatCents(5000), "Agrees"],
      ["INV-204", formatCents(10000), "Short"],
    ],
  },
]

const outcomes = [
  { title: "Automatically authorized", detail: "The three rows agree, so the rules can settle them.", tone: "border-[#059669]/40 bg-[#059669]/10 text-[#047857] dark:text-[#34D399]" },
  { title: "Human review required", detail: "The evidence is incomplete, so a person decides.", tone: "border-[#D97706]/40 bg-[#D97706]/10 text-[#B45309] dark:text-[#FBBF24]" },
  { title: "Financial discrepancy", detail: "The amounts do not meet, so nothing is forced to match.", tone: "border-[#DC2626]/40 bg-[#DC2626]/10 text-[#B91C1C] dark:text-[#F87171]" },
]

export function SourceFlow() {
  return (
    <div>
      <div className="grid gap-3 lg:grid-cols-[1fr_auto_1fr_auto_1fr] lg:items-stretch">
        {sources.map((source, index) => (
          <div key={source.title} className="contents">
            <article className="rounded-md border border-border bg-card p-4 shadow-sm">
              <div className="flex items-center gap-2">
                <source.icon className="size-4 text-primary" aria-hidden="true" />
                <h3 className="font-semibold">{source.title}</h3>
              </div>
              <ul className="mt-3 divide-y divide-border text-sm">
                {source.rows.map((row) => (
                  <li key={row[0]} className="flex items-center justify-between gap-3 py-2">
                    <span className="truncate">{row[0]}</span>
                    <span className="num shrink-0 text-muted-foreground">
                      {row[1]} · {row[2]}
                    </span>
                  </li>
                ))}
              </ul>
            </article>
            {index < sources.length - 1 ? (
              <div className="flex items-center justify-center text-muted-foreground" aria-hidden="true">
                <ArrowDown className="size-4 lg:hidden" />
                <span className="hidden text-lg lg:inline">+</span>
              </div>
            ) : null}
          </div>
        ))}
      </div>
      <div className="mx-auto flex max-w-md flex-col items-center py-4 text-center">
        <div className="h-6 w-px bg-border" aria-hidden="true" />
        <p className="rounded-md border border-primary/30 bg-accent px-4 py-2 text-sm font-medium text-accent-foreground">
          LedgerGuard compares the rows. It does not add the three amounts into one total.
        </p>
        <div className="h-6 w-px bg-border" aria-hidden="true" />
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        {outcomes.map((outcome) => (
          <article key={outcome.title} className={`rounded-md border p-4 ${outcome.tone}`}>
            <h3 className="font-semibold">{outcome.title}</h3>
            <p className="mt-1 text-sm leading-6">{outcome.detail}</p>
          </article>
        ))}
      </div>
      <p className="mt-3 text-sm text-muted-foreground">Illustrative rows. They are not a customer book and they are not a benchmark score.</p>
    </div>
  )
}
