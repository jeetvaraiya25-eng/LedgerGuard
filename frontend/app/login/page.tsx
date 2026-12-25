import type { Metadata } from "next"
import { Suspense } from "react"

import { CredentialsForm } from "@/components/auth/credentials-form"
import { LoadingState } from "@/components/shared/loading-state"

export const metadata: Metadata = { title: "Sign in" }

export default function LoginPage() {
  return (
    <Suspense fallback={<LoadingState label="Loading sign-in" />}>
      <CredentialsForm mode="login" />
    </Suspense>
  )
}
