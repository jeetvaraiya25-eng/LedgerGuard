"use client"

import { Menu } from "lucide-react"

import { productNav } from "@/components/layout/navigation"
import { ThemeSwitcher } from "@/components/layout/theme-switcher"
import { Button } from "@/components/ui/button"
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"

function ModuleList({ label }: { label: string }) {
  return (
    <nav aria-label={label} className="flex flex-col gap-1">
      {productNav.map((group) => (
        <div key={group.label} className="mb-3">
          {group.items.map((item) => {
            const Icon = item.icon
            return (
              <div
                key={item.label}
                className="flex min-h-11 items-center gap-3 rounded-md px-3 py-2 text-sm text-sidebar-foreground/80"
              >
                <Icon aria-hidden="true" className="size-4 shrink-0" />
                <span className="flex-1">{item.label}</span>
              </div>
            )
          })}
        </div>
      ))}
    </nav>
  )
}

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-full bg-background text-foreground lg:grid lg:grid-cols-[16rem_1fr]">
      <aside className="hidden border-r border-sidebar-border bg-sidebar text-sidebar-foreground lg:block">
        <div className="px-4 py-5">
          <p className="text-base font-semibold">LedgerGuard</p>
          <p className="mt-1 text-sm text-sidebar-foreground/70">Development preview</p>
        </div>
        <div className="px-2 pb-6">
          <ModuleList label="Planned modules" />
        </div>
      </aside>
      <div className="flex min-w-0 flex-col">
        <header className="flex h-16 items-center justify-between gap-3 border-b border-border px-4 sm:px-6">
          <div className="flex items-center gap-2">
            <Sheet>
              <SheetTrigger
                render={
                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    className="size-11 lg:hidden"
                    aria-label="Open planned modules"
                  >
                    <Menu aria-hidden="true" />
                  </Button>
                }
              />
              <SheetContent side="left" className="bg-sidebar text-sidebar-foreground">
                <SheetHeader>
                  <SheetTitle className="text-sidebar-foreground">Planned modules</SheetTitle>
                </SheetHeader>
                <div className="px-2">
                  <ModuleList label="Planned modules" />
                </div>
              </SheetContent>
            </Sheet>
            <p className="text-sm font-medium text-foreground">Application shell preview</p>
          </div>
          <ThemeSwitcher />
        </header>
        <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6">{children}</main>
      </div>
    </div>
  )
}
