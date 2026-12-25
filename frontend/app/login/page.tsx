import type { Metadata, Viewport } from "next"
import { Suspense } from "react"

import { CredentialsForm } from "@/components/auth/credentials-form"
import { LoadingState } from "@/components/shared/loading-state"

export const metadata: Metadata = { title: "Sign in" }

// Draw the glass background under the phone status bar and toolbar; content is padded by the safe areas.
export const viewport: Viewport = { viewportFit: "cover" }

export default function LoginPage() {
  return (
    <Suspense fallback={<LoadingState label="Loading sign-in" />}>
      <CredentialsForm mode="login" />
    </Suspense>
  )
}
