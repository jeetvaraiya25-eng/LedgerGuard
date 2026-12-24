import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { recordedRow } from "@/lib/landing/closing"
import styles from "./closing.module.css"

export function ClosingHorizon({ onReplay }: { onReplay: () => void }) {
  const [approved, review] = recordedRow
  const count = approved.value + review.value
  return (
    <section aria-labelledby="closing-title" className={styles.section}>
      <div className={styles.wrap}>
        <div data-arrive="" className={styles.summary}>
          <p>Sample run <span>{count} decisions</span></p>
          <div data-stagger="" className={styles.strip} aria-hidden="true">
            {Array.from({ length: count }, (_, i) => <i key={i} data-cleared={i < approved.value} />)}
          </div>
          <dl>
            {recordedRow.map((item) => <div key={item.label}><dt>{item.label}</dt><dd>{item.value}</dd></div>)}
          </dl>
        </div>
        <div data-arrive="" className={styles.call}>
          <h2 id="closing-title">Reconcile your records.</h2>
          <div className={styles.actions}>
            <Link href="/signup">Get started <ArrowUpRight size={18} aria-hidden="true" /></Link>
            <a href="#replay" onClick={onReplay}>Explore demo</a>
          </div>
        </div>
      </div>
    </section>
  )
}
