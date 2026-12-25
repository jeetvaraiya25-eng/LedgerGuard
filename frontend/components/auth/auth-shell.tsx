import { Check, FileText, Landmark, BookOpen } from "lucide-react"
import { interTight } from "@/components/landing/hero/font"
import styles from "./login.module.css"

import { Logo } from "@/components/brand/logo"

export function AuthShell({
  title,
  description,
  children,
}: {
  title: string
  description: string
  children: React.ReactNode
}) {
  return (
    <div className={`lg-light auth-page ${styles.login} ${interTight.variable}`}>
      <div className={styles.column}>
        {/* A full page load lets Safari pick the landing page's own top-bar colour. */}
        {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
        <a href="/" className={styles.brand}><Logo tone="mono" />LedgerGuard</a>
        <main>
          <h1>{title}</h1>
          <p>{description}</p>
          {children}
        </main>
      </div>
      <aside className={styles.scene} aria-label="Sample reconciliation">
        <div>
          <h2>Three records.<br />One match.</h2>
          <div className={styles.receipt}>
            <div>Sample · INV-100 <span><Check size={15}/> Matched</span></div>
            {([[Landmark, "Bank statement"], [BookOpen, "Ledger"], [FileText, "Invoice"]] as const).map(([Icon, label]) => (
              <div key={label}><Icon size={18}/>{label}<strong>$50.00</strong></div>
            ))}
            <div>Difference <strong>$0.00</strong></div>
          </div>
        </div>
      </aside>
    </div>
  )
}
