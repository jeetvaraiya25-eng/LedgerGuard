import Link from "next/link"
import { ArrowUp, ArrowUpRight } from "lucide-react"

import { Logo } from "@/components/brand/logo"
import { publicSections } from "@/components/layout/navigation"
import styles from "./closing/closing.module.css"

export function SiteFooter() {
  return (
    <footer className={styles.footer}>
      <div className={styles.wrap}>
        <div data-arrive="" className={styles.links}>
          <div>
            <a className={styles.brand} href="#top"><Logo tone="mono" className="size-7" />LedgerGuard</a>
            <p>LedgerGuard reconciles records. It does not execute payments.</p>
          </div>
          <nav aria-label="Footer">
            {publicSections.map(({ href, label }) => <a key={href} href={href}>{label}</a>)}
          </nav>
          <div className={styles.account}>
            <Link href="/login">Sign in</Link>
            <Link href="/signup">Get started</Link>
            <a href="https://github.com/jeetvaraiya25-eng/LedgerGuard">GitHub repository <ArrowUpRight size={14} aria-hidden="true" /></a>
          </div>
        </div>
        <div data-arrive="" className={styles.bottom}>
          <span>© 2026 Jeet Varaiya</span>
          <a href="#top">Back to top <ArrowUp size={15} aria-hidden="true" /></a>
        </div>
      </div>
    </footer>
  )
}
