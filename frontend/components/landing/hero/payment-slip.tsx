"use client"

import { BookOpenText, Check, Landmark, ReceiptText, Search } from "lucide-react"

import { Logo } from "@/components/brand/logo"
import { formatCents } from "@/lib/formatters/money"
import { engineCases, shortfallGapCents } from "@/lib/landing/engine-cases"

import styles from "./hero.module.css"

const sources = {
  bank: [Landmark, "Bank statement"],
  ledger: [BookOpenText, "Ledger"],
  invoices: [ReceiptText, "Invoice"],
} as const

export function PaymentSlip({ index, select }: { index: number; select: (index: number) => void }) {
  const item = engineCases[index]
  const matched = item.outcome === "authorized"
  const Status = matched ? Check : Search
  const row = item.records[0]
  const date = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(row.bookedOn))

  return (
    <div id="demo" className={styles.file} role="group" aria-label="Synthetic transaction preview">
      <div className={styles.folder}>
        <span><Logo tone="inverse" className="size-5" /> Payment review</span>
        <span>Sample data</span>
      </div>
      <div className={styles.paper}>
        <div className={styles.switcher}>
          {engineCases.slice(0, 2).map((example, i) => (
            <button key={example.id} type="button" aria-pressed={i === index} onClick={() => select(i)}>
              {example.label}
            </button>
          ))}
        </div>
        <div aria-live="polite" aria-atomic="true">
          <div key={item.id} className={styles.details}>
            <div className={styles.reference}>
              <span>{row.reference}</span>
              <time dateTime={row.bookedOn}>{date}</time>
            </div>
            <h2>{row.counterparty}</h2>
            <dl>
              {item.records.map((record) => {
                const [Icon, title] = sources[record.source]
                return (
                  <div key={record.source} className={styles.entry}>
                    <dt><Icon size={17} strokeWidth={1.6} aria-hidden="true" />{title}</dt>
                    <dd>{formatCents(record.amountCents)}</dd>
                  </div>
                )
              })}
            </dl>
            <div className={styles.verdict}>
              <Status size={20} aria-hidden="true" />
              <strong>{matched ? "Matched by rules" : "Needs review"}</strong>
              <span>{matched ? "No AI needed" : `${formatCents(shortfallGapCents)} short`}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
