import { formatCents } from "@/lib/formatters/money"

const metrics = [
  { label: "Scenario accuracy", value: "88%", note: "22/25" },
  { label: "Allocation precision", value: "100%", note: "76/76" },
  { label: "Allocation F1", value: "98.06%", note: "152/155" },
  { label: "Wrongful auto-resolutions", value: "0", note: "0/25" },
]

const activity = [
  { name: "Northwind Supplies", ref: "INV-100", amount: formatCents(5000), state: "Authorized", tone: "text-[#34D399]" },
  { name: "Harbor Paper", ref: "INV-204", amount: formatCents(10000), state: "In review", tone: "text-[#FBBF24]" },
  { name: "Brindle Paper Co", ref: "INV-118", amount: formatCents(24000), state: "Held", tone: "text-[#F87171]" },
]

export function HeroPreview() {
  return (
    <div id="demo" className="scroll-mt-24 overflow-hidden rounded-md border border-[#1E293B] bg-[#0B1220] text-[#E2E8F0] shadow-[0_24px_60px_-32px_rgba(15,23,42,0.7)]">
      <div className="flex items-center justify-between border-b border-white/10 px-4 py-3">
        <div className="flex items-center gap-2">
          <span className="size-2 rounded-full bg-[#F87171]" />
          <span className="size-2 rounded-full bg-[#FBBF24]" />
          <span className="size-2 rounded-full bg-[#34D399]" />
          <p className="ml-2 text-sm font-medium">Reconciliation overview</p>
        </div>
        <p className="text-xs text-[#94A3B8]">Synthetic v1 · development</p>
      </div>
      <div className="grid gap-px bg-white/10 sm:grid-cols-3">
        {[
          ["Bank", "32"],
          ["Ledger", "35"],
          ["Invoices", "33"],
        ].map(([label, count]) => (
          <div key={label} className="bg-[#0B1220] px-4 py-3">
            <p className="text-xs text-[#94A3B8]">{label}</p>
            <p className="num text-lg font-semibold">{count}</p>
          </div>
        ))}
      </div>
      <div className="grid gap-4 p-4 lg:grid-cols-[1.1fr_0.9fr]">
        <div>
          <p className="text-xs font-medium tracking-wide text-[#94A3B8] uppercase">Decision status</p>
          <div className="mt-2 grid grid-cols-2 gap-2">
            <div className="rounded-md bg-white/5 px-3 py-2">
              <p className="text-xs text-[#94A3B8]">Automatic</p>
              <p className="num text-xl font-semibold text-[#34D399]">16</p>
            </div>
            <div className="rounded-md bg-white/5 px-3 py-2">
              <p className="text-xs text-[#94A3B8]">Human review</p>
              <p className="num text-xl font-semibold text-[#FBBF24]">14</p>
            </div>
          </div>
          <div className="mt-3 h-1.5 overflow-hidden rounded-sm bg-white/10" aria-hidden="true">
            <div className="h-full w-[53%] bg-[#34D399]" />
          </div>
          <p className="mt-3 text-xs font-medium tracking-wide text-[#94A3B8] uppercase">Agent workflow</p>
          <ol className="mt-2 space-y-1.5 text-sm">
            {[
              ["Match", "Rules, before any model"],
              ["Investigate", "Proposal with citations"],
              ["Verify", "Separate check"],
              ["Integrity", "Deterministic gate"],
              ["Review", "Person, when required"],
            ].map(([title, detail]) => (
              <li key={title} className="flex items-center justify-between gap-3 rounded-md bg-white/5 px-3 py-1.5">
                <span className="font-medium">{title}</span>
                <span className="text-xs text-[#94A3B8]">{detail}</span>
              </li>
            ))}
          </ol>
        </div>
        <div>
          <p className="text-xs font-medium tracking-wide text-[#94A3B8] uppercase">Recent activity</p>
          <ul className="mt-2 divide-y divide-white/10 rounded-md border border-white/10">
            {activity.map((row) => (
              <li key={row.ref} className="px-3 py-2">
                <div className="flex items-center justify-between gap-2">
                  <p className="truncate text-sm font-medium">{row.name}</p>
                  <p className={`shrink-0 text-xs font-medium ${row.tone}`}>{row.state}</p>
                </div>
                <p className="num mt-0.5 text-xs text-[#94A3B8]">
                  {row.ref} · {row.amount}
                </p>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs leading-5 text-[#94A3B8]">
            Activity rows are an illustration. The 16 and 14 counts are the recorded deterministic result.
          </p>
        </div>
      </div>
      <div className="border-t border-white/10 px-4 py-3">
        <p className="text-xs font-medium text-[#93C5FD]">Recorded deterministic benchmark · synthetic v1 development dataset</p>
        <dl className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
          {metrics.map((metric) => (
            <div key={metric.label}>
              <dt className="text-[11px] leading-4 text-[#94A3B8]">{metric.label}</dt>
              <dd className="num text-lg font-semibold">{metric.value}</dd>
              <p className="num text-[11px] text-[#64748B]">{metric.note}</p>
            </div>
          ))}
        </dl>
        <p className="mt-2 text-[11px] leading-4 text-[#94A3B8]">
          Not live customer data. Not a demonstrated live AI accuracy gain.
        </p>
      </div>
    </div>
  )
}
