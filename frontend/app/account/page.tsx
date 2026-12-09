import { AccountPanel } from "@/components/auth/account-panel"
import { AuthShell } from "@/components/auth/auth-shell"

export default function AccountPage() {
  return (
    <AuthShell
      title="Account"
      description="This page shows the signed-in profile and workspaces owned by that account. Financial records are not available."
    >
      <AccountPanel />
    </AuthShell>
  )
}
