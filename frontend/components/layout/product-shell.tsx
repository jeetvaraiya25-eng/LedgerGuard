"use client"

import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { Suspense } from "react"
import { ChevronLeft, Menu, PanelLeft } from "lucide-react"
import { useState } from "react"

import { Logo } from "@/components/brand/logo"
import { productNav } from "@/components/layout/navigation"
import { ThemeSwitcher } from "@/components/layout/theme-switcher"
import { WorkspaceProvider, useWorkspace } from "@/components/layout/workspace-context"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { createBrowserSupabase } from "@/lib/supabase/browser"
import { cn } from "@/lib/utils"

function navHref(href: string, preview: boolean) {
  return preview ? href.replace("/app", "/dev/preview") : href
}

function NavLinks({ preview, collapsed, onNavigate }: { preview: boolean; collapsed: boolean; onNavigate?: () => void }) {
  const pathname = usePathname()
  return (
    <div className="flex flex-col gap-5">
      {productNav.map((group) => (
        <div key={group.label}>
          {collapsed ? null : (
            <p className="px-3 pb-1 text-xs font-medium tracking-wide text-sidebar-foreground/60 uppercase">{group.label}</p>
          )}
          <nav aria-label={group.label} className="flex flex-col gap-0.5">
            {group.items.map((item) => {
              const href = navHref(item.href, preview)
              const active = pathname === href || (item.href !== "/app" && pathname.startsWith(`${href}/`))
              const Icon = item.icon
              return (
                <Link
                  key={item.href}
                  href={href}
                  onClick={onNavigate}
                  aria-current={active ? "page" : undefined}
                  title={item.label}
                  className={cn(
                    "flex min-h-10 items-center gap-3 rounded-md px-3 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sidebar-ring",
                    active ? "bg-sidebar-accent text-white" : "text-sidebar-foreground/80 hover:bg-sidebar-accent/70 hover:text-white",
                    collapsed && "justify-center px-0",
                  )}
                >
                  <Icon aria-hidden="true" className="size-4 shrink-0" />
                  {collapsed ? <span className="sr-only">{item.label}</span> : <span>{item.label}</span>}
                </Link>
              )
            })}
          </nav>
        </div>
      ))}
    </div>
  )
}

function ShellFrame({ children }: { children: React.ReactNode }) {
  const workspace = useWorkspace()
  const router = useRouter()
  const pathname = usePathname()
  const preview = workspace.mode === "preview"
  const [collapsed, setCollapsed] = useState(false)
  const crumbs = pathname
    .split("/")
    .filter((part) => part && part !== "app" && part !== "dev" && part !== "preview")

  async function signOut() {
    const supabase = createBrowserSupabase()
    if (supabase) {
      await supabase.auth.signOut()
    }
    router.replace("/login")
  }

  return (
    <div className="min-h-full bg-background text-foreground lg:grid" style={{ gridTemplateColumns: collapsed ? "4.5rem 1fr" : "15.5rem 1fr" }}>
      <aside className="hidden min-h-full flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground lg:flex">
        <div className={cn("flex items-center gap-2 px-3 py-4", collapsed && "justify-center")}>
          <Logo className="size-8 text-white" />
          {collapsed ? null : (
            <div>
              <p className="text-sm font-semibold tracking-tight">LedgerGuard</p>
              <p className="text-xs text-sidebar-foreground/60">Financial close</p>
            </div>
          )}
        </div>
        <div className="flex-1 overflow-y-auto px-2 pb-4">
          <NavLinks preview={preview} collapsed={collapsed} />
        </div>
        <button
          type="button"
          className="m-2 flex min-h-10 items-center justify-center gap-2 rounded-md text-sm text-sidebar-foreground/80 hover:bg-sidebar-accent"
          onClick={() => setCollapsed((value) => !value)}
        >
          <PanelLeft aria-hidden="true" className="size-4" />
          {collapsed ? <span className="sr-only">Expand sidebar</span> : <span>Collapse</span>}
        </button>
      </aside>
      <div className="flex min-w-0 flex-col">
        <header className="flex h-14 items-center justify-between gap-3 border-b border-border bg-card px-4">
          <div className="flex min-w-0 items-center gap-2">
            <Sheet>
              <SheetTrigger
                render={
                  <Button type="button" variant="outline" size="icon" className="lg:hidden" aria-label="Open navigation">
                    <Menu aria-hidden="true" />
                  </Button>
                }
              />
              <SheetContent side="left" className="w-72 bg-sidebar text-sidebar-foreground">
                <SheetHeader>
                  <SheetTitle className="text-sidebar-foreground">LedgerGuard</SheetTitle>
                </SheetHeader>
                <div className="px-2">
                  <NavLinks preview={preview} collapsed={false} />
                </div>
              </SheetContent>
            </Sheet>
            <nav aria-label="Breadcrumb" className="hidden min-w-0 items-center gap-1 text-sm text-muted-foreground sm:flex">
              <span>Workspace</span>
              {crumbs.map((crumb) => (
                <span key={crumb} className="truncate">
                  <span aria-hidden="true"> / </span>
                  {crumb}
                </span>
              ))}
            </nav>
          </div>
          <div className="flex items-center gap-2">
            {workspace.workspaces.length > 1 ? (
              <label className="sr-only" htmlFor="workspace-select">Workspace</label>
            ) : null}
            <select
              id="workspace-select"
              className="h-9 max-w-36 rounded-md border border-border bg-background px-2 text-sm sm:max-w-48"
              value={workspace.workspaceId ?? ""}
              onChange={(event) => workspace.selectWorkspace(event.target.value)}
              disabled={workspace.workspaces.length === 0}
            >
              {workspace.workspaces.length === 0 ? <option value="">No workspace</option> : null}
              {workspace.workspaces.map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </select>
            <ThemeSwitcher />
            <details className="relative">
              <summary className="flex h-9 max-w-28 cursor-pointer list-none items-center truncate rounded-md border border-border px-3 text-sm sm:max-w-52">
                {workspace.email ?? "Account"}
              </summary>
              <div className="absolute right-0 z-20 mt-1 w-52 rounded-md border border-border bg-card p-2 shadow-sm">
                <Link className="block rounded-md px-2 py-2 text-sm hover:bg-muted" href={preview ? "/dev/preview/settings" : "/app/settings"}>
                  Settings
                </Link>
                {preview ? (
                  <p className="px-2 py-2 text-sm text-muted-foreground">Preview has no session.</p>
                ) : (
                  <button type="button" className="block w-full rounded-md px-2 py-2 text-left text-sm hover:bg-muted" onClick={() => void signOut()}>
                    Sign out
                  </button>
                )}
              </div>
            </details>
          </div>
        </header>
        {preview ? (
          <p className="border-b border-warning/40 bg-warning/10 px-4 py-2 text-sm text-foreground">
            Development preview of the synthetic demonstration. These figures are not live books.
          </p>
        ) : null}
        <main className="min-w-0 flex-1 px-4 py-6 sm:px-6">{children}</main>
      </div>
    </div>
  )
}

export function ProductShell({ mode, children }: { mode: "live" | "preview"; children: React.ReactNode }) {
  return (
    <WorkspaceProvider mode={mode}>
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:bg-card focus:px-3 focus:py-2">
        Skip to content
      </a>
      <Suspense fallback={<div className="p-6 text-sm">Loading workspace</div>}>
        <ShellFrame>
          <div id="content">{children}</div>
        </ShellFrame>
      </Suspense>
    </WorkspaceProvider>
  )
}

export function PageHeading({
  title,
  description,
  action,
}: {
  title: string
  description: string
  action?: React.ReactNode
}) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="max-w-3xl">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-2 text-sm leading-6 text-muted-foreground">{description}</p>
      </div>
      {action}
    </div>
  )
}

export function BackLink({ href, children }: { href: string; children: string }) {
  return (
    <Link href={href} className="mb-3 inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline">
      <ChevronLeft aria-hidden="true" className="size-4" />
      {children}
    </Link>
  )
}
