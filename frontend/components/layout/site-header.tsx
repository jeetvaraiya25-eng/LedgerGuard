"use client"

import Link from "next/link"
import { Menu } from "lucide-react"

import { Logo } from "@/components/brand/logo"
import { ThemeSwitcher } from "@/components/layout/theme-switcher"
import { publicSections } from "@/components/layout/navigation"
import { Button } from "@/components/ui/button"
import { Sheet, SheetClose, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"

const linkClass =
  "text-sm font-medium text-muted-foreground underline-offset-4 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background">
      <div className="mx-auto grid h-16 max-w-6xl grid-cols-[1fr_auto] items-center gap-3 px-4 sm:px-6 lg:grid-cols-[auto_1fr_auto]">
        <Link href="#top" className="flex items-center gap-2.5 text-foreground">
          <Logo className="size-8 shrink-0" />
          <span className="text-base font-semibold tracking-tight">LedgerGuard</span>
        </Link>
        <nav aria-label="Page sections" className="hidden items-center justify-center gap-5 lg:flex">
          {publicSections.map((section) => (
            <a key={section.href} href={section.href} className={linkClass}>
              {section.label}
            </a>
          ))}
        </nav>
        <div className="flex items-center justify-end gap-1.5 sm:gap-2">
          <ThemeSwitcher />
          <Link href="/login" className={`${linkClass} hidden h-11 items-center px-2 sm:inline-flex`}>
            Sign in
          </Link>
          <Link
            href="/signup"
            className="inline-flex h-11 items-center rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          >
            Get started
          </Link>
          <Sheet>
            <SheetTrigger
              render={
                <Button type="button" variant="outline" size="icon" className="size-11 lg:hidden" aria-label="Open navigation">
                  <Menu aria-hidden="true" />
                </Button>
              }
            />
            <SheetContent side="left" className="w-72">
              <SheetHeader>
                <SheetTitle className="flex items-center gap-2">
                  <Logo className="size-7" />
                  LedgerGuard
                </SheetTitle>
              </SheetHeader>
              <nav aria-label="Mobile sections" className="flex flex-col gap-1 px-4">
                {publicSections.map((section) => (
                  <SheetClose
                    key={section.href}
                    render={
                      <a
                        href={section.href}
                        className="rounded-md px-3 py-3 text-base font-medium text-foreground hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                      >
                        {section.label}
                      </a>
                    }
                  />
                ))}
                <SheetClose
                  render={
                    <Link href="/login" className="rounded-md px-3 py-3 text-base font-medium hover:bg-muted">
                      Sign in
                    </Link>
                  }
                />
                <SheetClose
                  render={
                    <Link href="/signup" className="mx-3 mt-2 inline-flex h-11 items-center justify-center rounded-md bg-primary text-sm font-medium text-primary-foreground">
                      Get started
                    </Link>
                  }
                />
              </nav>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  )
}
