"use client"

import { useContext } from "react"
import { DashboardPath } from "./dashboard-path"

export function DashboardSkeleton({ compact = false }: { compact?: boolean }) {
  const path = useContext(DashboardPath).replace(/^\/(app|dev\/preview)/, "")
  const overview = !compact && !path
  const cards = !compact && ["/agents", "/new", "/settings", "/reviews"].includes(path)
  return (
    <div className="dashboard-skeleton space-y-4" role="status" aria-label="Loading workspace data">
      {!compact && <div className="flex items-center justify-between py-2">
        <div className="placeholder h-9 w-2/5 max-w-64" />
        {overview && <div className="placeholder h-10 w-1/3 max-w-44 rounded-full" />}
      </div>}
      {overview && <>
        <div className="placeholder h-40 rounded-3xl" />
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          {[0,1,2,3].map(i => <div key={i} className="placeholder h-32 rounded-2xl" />)}
        </div>
      </>}
      {overview || cards ? (
        <div className={path === "/agents" ? "grid gap-3 md:grid-cols-2 xl:grid-cols-3" : "grid gap-4 md:grid-cols-2"}>
          {Array.from({ length: path === "/agents" ? 6 : 2 }, (_, i) => (
            <div key={i} className="skeleton-panel space-y-5 rounded-2xl p-5">
              <div className="placeholder h-5 w-2/5" />
              <div className={overview ? "placeholder h-36" : "placeholder h-10"} />
            </div>
          ))}
        </div>
      ) : (
        <div className="skeleton-panel divide-y divide-border rounded-2xl px-5">
          {Array.from({ length: compact ? 3 : 7 }, (_, i) => (
            <div key={i} className="flex justify-between gap-4 py-5">
              <div className={i % 2 ? "placeholder h-4 w-1/3" : "placeholder h-4 w-2/5"} />
              <div className="placeholder h-4 w-1/5" />
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
