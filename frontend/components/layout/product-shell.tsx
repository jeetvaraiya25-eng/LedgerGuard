"use client"

import { WorkspaceTour } from "@/components/layout/workspace-tour"

import "./workspace.css"
import authStyles from "@/components/auth/login.module.css"
import { interTight } from "@/components/landing/hero/font"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { useContext, useLayoutEffect, Suspense, useState, useEffect, useRef } from "react"
import { ChevronLeft, Menu, PanelLeft } from "lucide-react"

import { Logo } from "@/components/brand/logo"
import { productNav } from "@/components/layout/navigation"
import { ThemeSwitcher } from "@/components/layout/theme-switcher"
import { Check, ChevronDown, Layers, LogOut, Settings } from "lucide-react"
import { WorkspaceProvider, useWorkspace } from "@/components/layout/workspace-context"
import { DataState } from "@/components/shared/data-state"
import { AccountPanel } from "@/components/auth/account-panel"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { createBrowserSupabase } from "@/lib/supabase/browser"
import { cn } from "@/lib/utils"

import { DashboardPath } from "./dashboard-path"

// Only the URL reader needs to suspend for dynamic run IDs. Keep one
// navigation tree mounted so route resolution cannot block session startup.
function RouteObserver({ onPath }: { onPath: (path: string) => void }) {
  const pathname = usePathname()
  useLayoutEffect(() => onPath(pathname), [pathname, onPath])
  return null
}

function navHref(href: string, preview: boolean) {
  return preview ? href.replace("/app", "/dev/preview") : href
}

function NavLinks({ preview, collapsed, onNavigate }: { preview: boolean; collapsed: boolean; onNavigate?: () => void }) {
  const observed = usePathname()
  const fallback = useContext(DashboardPath)
  const pathname = observed || fallback
  const [pending, setPending] = useState<string | null>(null)
  const [seenPath, setSeenPath] = useState(pathname)
  if (pathname !== seenPath) {
    setSeenPath(pathname)
    setPending(null)
  }
  const currentPath = pending && pending !== pathname ? pending : pathname
  return (
    <div className="work-nav flex flex-col gap-6">
      {productNav.map((group) => (
        <div key={group.label}>
          {collapsed ? null : (
            <p className="px-3 pb-1 text-xs font-medium tracking-wide text-sidebar-foreground/60 uppercase">{group.label}</p>
          )}
          <nav aria-label={group.label} className="flex flex-col gap-0.5">
            {group.items.map((item) => {
              const href = navHref(item.href, preview)
              const active = currentPath === href || (item.href !== "/app" && currentPath.startsWith(`${href}/`))
              const Icon = item.icon
              return (
                <Link
                  key={item.href}
                  href={href}
                  prefetch
                  onClick={() => {
                    setPending(href)
                    onNavigate?.()
                  }}
                  aria-current={active ? "page" : undefined}
                  title={item.label}
                  className={cn(
                    "flex min-h-10 items-center gap-3 rounded-md px-3 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sidebar-ring",
                    active ? "bg-sidebar-accent text-sidebar-foreground" : "text-sidebar-foreground/80 hover:bg-sidebar-accent/70 hover:text-sidebar-foreground",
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
  const pathname = useContext(DashboardPath)
  const shell = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const frame = requestAnimationFrame(() => shell.current?.setAttribute("data-nav-ready", ""))
    return () => cancelAnimationFrame(frame)
  }, [])
  const preview = workspace.mode === "preview"
  const [open, setOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(false)
  // Cached pages can retain their headings after navigation. Only the
  // active route determines whether the toolbar needs a separate row.
  const route = pathname.replace(/^\/(?:app|dev\/preview)/, "")
  const separateToolbar = !route || route === "/" || route.startsWith("/runs/")
  const header = useRef<HTMLElement>(null)
  const needsWorkspace = !preview && !["/app/settings", "/app/benchmarks"].includes(pathname)
  const setup = needsWorkspace && workspace.status === "empty"
  const [notice, setNotice] = useState("")
  useEffect(() => {
    if (preview || !["ready", "empty"].includes(workspace.status)) return
    const kind = document.cookie.match(/(?:^|; )lg-welcome=([a-z-]+)/)?.[1]
    if (!kind) return
    const show = window.setTimeout(() => {
      document.cookie = "lg-welcome=; Path=/app; Max-Age=0; SameSite=Lax"
      setNotice(kind === "created" ? "Account created successfully" :
        kind === "confirmed" ? "Email confirmed. Your account is ready." : "Signed in successfully")
    }, 0)
    return () => window.clearTimeout(show)
  }, [preview, workspace.status])
  useEffect(() => {
    if (!notice) return
    const hide = window.setTimeout(() => setNotice(""), 4500)
    return () => window.clearTimeout(hide)
  }, [notice])
  useEffect(() => {
    const closeMenu = (event: Event) => {
      const menu = header.current?.querySelector<HTMLDetailsElement>("details[open]")
      if (!menu) return
      if (event instanceof KeyboardEvent) {
        if (event.key !== "Escape") return
        menu.querySelector("summary")?.focus()
      } else if (menu.contains(event.target as Node)) return
      menu.open = false
    }
    document.addEventListener("pointerdown", closeMenu)
    document.addEventListener("keydown", closeMenu)
    return () => {
      document.removeEventListener("pointerdown", closeMenu)
      document.removeEventListener("keydown", closeMenu)
    }
  }, [])

  const [logoutError, setLogoutError] = useState(false)
  async function signOut() {
    const supabase = createBrowserSupabase()
    if (!supabase || (await supabase.auth.signOut().catch(() => ({ error: true }))).error) {
      setLogoutError(true)
      return
    }
    router.replace("/login")
  }

  return (
    <div ref={shell} data-setup={setup || undefined} className={cn("workspace min-h-full bg-background text-foreground lg:grid", setup && ["lg-light", authStyles.canvas, interTight.variable])} style={{ gridTemplateColumns: collapsed ? "4.5rem minmax(0,1fr)" : "15rem minmax(0,1fr)" }}>
      {!setup && <aside className="hidden min-h-full flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground lg:flex">
        <div className={cn("flex items-center gap-2 px-3 py-4", collapsed && "justify-center")}>
          <Logo tone="inverse" className="size-7" />
          {collapsed ? null : (
            <div>
              <p className="text-lg font-semibold tracking-tight">LedgerGuard</p>
            </div>
          )}
        </div>
        <div className="flex-1 overflow-y-auto px-2 pb-4">
          <Suspense fallback={null}>
            <NavLinks preview={preview} collapsed={collapsed} />
          </Suspense>
        </div>
        <button
          type="button"
          className="mx-2 mb-16 flex min-h-10 items-center justify-center gap-2 rounded-md text-sm text-sidebar-foreground/80 hover:bg-sidebar-accent"
          onClick={() => setCollapsed((value) => !value)}
        >
          <PanelLeft aria-hidden="true" className="size-4" />
          {collapsed ? <span className="sr-only">Expand sidebar</span> : <span>Collapse</span>}
        </button>
      </aside>}
      <div className="workspace-body flex min-w-0 flex-col" data-separate-toolbar={separateToolbar || undefined}>
        <header ref={header} className="flex h-16 items-center justify-between gap-3 border-b border-border bg-card px-4">
          <div className="flex min-w-0 items-center gap-2">
            {setup ? <div className="flex items-center gap-2 text-lg font-semibold tracking-tight"><Logo tone="mono" className="size-7 dark:invert" />LedgerGuard</div> : <>
            <Sheet open={open} onOpenChange={setOpen}>
              <SheetTrigger
                render={
                  <Button type="button" variant="outline" size="icon" className="lg:hidden" aria-label="Open navigation">
                    <Menu aria-hidden="true" />
                  </Button>
                }
              />
              <SheetContent side="left" className="workspace-drawer overflow-y-auto w-72 bg-sidebar text-sidebar-foreground">
                <SheetHeader>
                  <SheetTitle className="flex gap-2 items-center text-sidebar-foreground"><Logo tone="inverse" /> LedgerGuard</SheetTitle>
                  <p className="truncate text-sm text-sidebar-foreground/70">{workspace.workspaceName}</p>
                </SheetHeader>
                <div className="px-2">
                  <Suspense fallback={null}>
                    <NavLinks preview={preview} collapsed={false} onNavigate={() => setOpen(false)} />
                  </Suspense>
                </div>
              </SheetContent>
            </Sheet>
            {preview && <span className="text-xs text-muted-foreground">Sample data</span>}
            </>}
          </div>
          <div className="flex items-center gap-2">
            {!setup && <ThemeSwitcher />}
            {!setup && workspace.workspaceName && (workspace.workspaces.length === 1 ? (
              <span role="group" aria-label="Workspace" className="workspace-label"><Layers size={16} aria-hidden="true" /><span>{workspace.workspaceName}</span></span>
            ) : (
              <details className="relative" name="workspace-tools">
                <summary className="workspace-label" aria-label={"Switch workspace, " + workspace.workspaceName}>
                  <Layers size={16} aria-hidden="true" /><span>{workspace.workspaceName}</span><ChevronDown size={14} />
                </summary>
                <div className="glass-menu">
                  <p>Workspaces</p>
                  {workspace.workspaces.map(item => (
                    <button key={item.id} type="button" aria-pressed={item.id === workspace.workspaceId}
                      onClick={event => {
                        event.currentTarget.closest("details")?.removeAttribute("open")
                        if (item.id === workspace.workspaceId) return
                        workspace.selectWorkspace(item.id)
                        if (pathname.startsWith("/app/runs/")) router.replace("/app/runs")
                      }}>
                      {item.name}{item.id === workspace.workspaceId && <Check size={16} />}
                    </button>
                  ))}
                </div>
              </details>
            ))}
            <details className="relative" name="workspace-tools">
              <summary className="flex h-9 max-w-28 cursor-pointer list-none items-center truncate rounded-md border border-border px-3 text-sm sm:max-w-52">
                <span className="sr-only">{workspace.email ?? "Account"}</span><span aria-hidden="true">{workspace.email?.charAt(0).toUpperCase() || "A"}</span>
              </summary>
              <div className="glass-menu">
                <p className="truncate px-2 py-2 text-xs text-muted-foreground">{workspace.email}</p>
                <Link className="block rounded-md px-2 py-2 text-sm hover:bg-muted" onClick={(event) => event.currentTarget.closest("details")?.removeAttribute("open")} href={preview ? "/dev/preview/settings" : "/app/settings"}>
                  <Settings size={16} /> Settings
                </Link>
                {workspace.status === "ready" && <WorkspaceTour menu base={preview ? "/dev/preview" : "/app"} />}
                {logoutError && <p role="alert">Sign out failed. Please retry.</p>}
                {preview ? (
                  <p className="px-2 py-2 text-sm text-muted-foreground">Preview has no session.</p>
                ) : (
                  <button type="button" className="block w-full rounded-md px-2 py-2 text-left text-sm hover:bg-muted" onClick={() => void signOut()}>
                    <LogOut size={16} /> Sign out
                  </button>
                )}
              </div>
            </details>
          </div>
        </header>
        {notice && <div className="welcome-notice" role="status"><span aria-hidden="true">✓</span> {notice}</div>}
        <main id="content" className="min-w-0 flex-1 px-4 py-6 sm:px-6" key={needsWorkspace ? workspace.workspaceId : "shared"}>
          {setup ? (
            <AccountPanel onboarding onWorkspaceCreated={workspace.refresh} />
          ) : needsWorkspace && workspace.status !== "ready" ? (
            <DataState status={workspace.status === "loading" ? "loading" : "error"}
              error={{ message: workspace.error ?? "Workspace unavailable." }} onRetry={workspace.refresh}>
              {null}
            </DataState>
          ) : children}
        </main>
      </div>
    </div>
  )
}

export function ProductShell({ mode, children }: { mode: "live" | "preview"; children: React.ReactNode }) {
  const [path, setPath] = useState(mode === "live" ? "/app" : "/dev/preview")
  return (
    <WorkspaceProvider mode={mode}>
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:bg-card focus:px-3 focus:py-2">
        Skip to content
      </a>
      <Suspense fallback={null}>
        <RouteObserver onPath={setPath} />
      </Suspense>
      <DashboardPath.Provider value={path}>
        <ShellFrame>{children}</ShellFrame>
      </DashboardPath.Provider>
    </WorkspaceProvider>
  )
}

export function PageHeading({
  title,
  description,
  action,
}: {
  title: string
  description?: string
  action?: React.ReactNode
}) {
  return (
    <div className="page-heading mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="max-w-3xl">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-2 text-sm leading-6 text-muted-foreground">{description}</p>}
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
