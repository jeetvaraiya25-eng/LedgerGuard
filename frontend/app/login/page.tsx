import { Suspense } from "react"

import { CredentialsForm } from "@/components/auth/credentials-form"
import { LoadingState } from "@/components/shared/loading-state"

export default function LoginPage() {
  return (
    <Suspense fallback={<LoadingState label="Loading sign-in" />}>
      <CredentialsForm mode="login" />
    </Suspense>
  )
}
