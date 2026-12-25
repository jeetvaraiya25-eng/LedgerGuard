import type { Metadata } from "next"
import { Suspense } from "react"

import { CredentialsForm } from "@/components/auth/credentials-form"
import { LoadingState } from "@/components/shared/loading-state"

export const metadata: Metadata = { title: "Create an account" }

export default function SignupPage() {
  return (
    <Suspense fallback={<LoadingState label="Loading account form" />}>
      <CredentialsForm mode="signup" />
    </Suspense>
  )
}
