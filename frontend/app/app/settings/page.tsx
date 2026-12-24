"use client"

import { AccountPanel } from "@/components/auth/account-panel"
import { PageHeading } from "@/components/layout/product-shell"
import { useWorkspace } from "@/components/layout/workspace-context"

export default function SettingsPage() {
  const workspace = useWorkspace()
  return (
    <div>
      <PageHeading title="Settings" />
      <div className="account-panels">
        <AccountPanel onWorkspaceCreated={workspace.refresh} />
      </div>
    </div>
  )
}
