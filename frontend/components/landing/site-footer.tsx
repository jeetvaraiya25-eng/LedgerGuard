import Link from "next/link"

import { Logo } from "@/components/brand/logo"
import { publicSections } from "@/components/layout/navigation"

export function SiteFooter() {
  return (
    <footer className="border-t border-border bg-card">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:px-6 md:grid-cols-[1.3fr_1fr_1fr]">
        <div>
          <div className="flex items-center gap-2">
            <Logo className="size-8" />
            <p className="text-base font-semibold">LedgerGuard</p>
          </div>
          <p className="mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
            Evidence-driven reconciliation for bank statements, ledgers, and invoices. A solo project by Jeet Varaiya for the Zyrelyx Global AI Hackathon 2026.
          </p>
          <p className="mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
            LedgerGuard records internal reconciliation decisions. It does not execute payments.
          </p>
        </div>
        <nav aria-label="Footer" className="grid content-start gap-2 text-sm">
          <p className="font-medium text-foreground">Product</p>
          {publicSections.map((section) => (
            <a key={section.href} href={section.href} className="text-muted-foreground underline-offset-4 hover:underline">
              {section.label}
            </a>
          ))}
        </nav>
        <div className="grid content-start gap-2 text-sm">
          <p className="font-medium text-foreground">Account</p>
          <Link href="/login" className="text-muted-foreground underline-offset-4 hover:underline">
            Sign in
          </Link>
          <Link href="/signup" className="text-muted-foreground underline-offset-4 hover:underline">
            Get started
          </Link>
          <a href="https://github.com/jeetvaraiya25-eng/LedgerGuard" className="text-muted-foreground underline-offset-4 hover:underline">
            GitHub repository
          </a>
        </div>
      </div>
    </footer>
  )
}
