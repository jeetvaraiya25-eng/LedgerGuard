import type { Metadata, Viewport } from "next"
import { Suspense } from "react"

import { CredentialsForm } from "@/components/auth/credentials-form"
import { LoadingState } from "@/components/shared/loading-state"

export const metadata: Metadata = { title: "Create an account" }

// Draw the glass background under the phone status bar and toolbar; content is padded by the safe areas.
export const viewport: Viewport = { viewportFit: "cover" }

export default function SignupPage() {
  return (
    <Suspense fallback={<LoadingState label="Loading account form" />}>
      <CredentialsForm mode="signup" />
    </Suspense>
  )
}
