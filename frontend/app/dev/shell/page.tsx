import { notFound } from "next/navigation"

import { AppShell } from "@/components/layout/app-shell"
import { PageHeader } from "@/components/layout/page-header"
import { ServiceStatus } from "@/components/layout/service-status"
import { EmptyState } from "@/components/shared/empty-state"
import { StatusBadge } from "@/components/shared/status-badge"

export default function DevelopmentShellPage() {
  if (process.env.NODE_ENV === "production") {
    notFound()
  }

  return (
    <AppShell>
      <div className="space-y-8">
        <StatusBadge tone="info">Development only</StatusBadge>
        <PageHeader
          eyebrow="Not a signed-in workspace"
          title="Application shell preview"
          description="This layout is a development preview of navigation that does not exist yet. Authentication is not implemented, and these modules do not open financial records."
        />
        <EmptyState
          title="No workspace is available"
          description="A private workspace will belong to a signed-in user. Sign-in, profile creation, and ownership checks are still unbuilt, so this preview does not load records."
        />
        <section aria-labelledby="api-status-heading" className="space-y-3">
          <h2 id="api-status-heading" className="text-base font-semibold">
            Local API
          </h2>
          <ServiceStatus />
        </section>
      </div>
    </AppShell>
  )
}
