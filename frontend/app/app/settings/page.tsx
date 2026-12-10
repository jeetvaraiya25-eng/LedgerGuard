import { AccountPanel } from "@/components/auth/account-panel"
import { PageHeading } from "@/components/layout/product-shell"

export default function SettingsPage() {
  return (
    <div>
      <PageHeading
        title="Settings"
        description="Profile, workspaces, password, and sign-out use the existing account API. Provider keys and database credentials are not shown here."
      />
      <AccountPanel />
    </div>
  )
}
