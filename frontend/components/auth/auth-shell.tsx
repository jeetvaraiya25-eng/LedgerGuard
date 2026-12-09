import Link from "next/link"

import { ThemeSwitcher } from "@/components/layout/theme-switcher"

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
    <div className="min-h-full bg-background">
      <header className="flex h-16 items-center justify-between border-b border-border px-4 sm:px-6">
        <Link href="/" className="text-base font-semibold tracking-tight">
          LedgerGuard
        </Link>
        <ThemeSwitcher />
      </header>
      <main className="mx-auto w-full max-w-md px-4 py-10">
        <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-3 text-base leading-7 text-muted-foreground">{description}</p>
        <div className="mt-8">{children}</div>
      </main>
    </div>
  )
}
