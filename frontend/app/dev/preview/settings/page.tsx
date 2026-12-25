import { notFound } from "next/navigation"

import { CurrencyPreview } from "@/components/auth/currency-preview"
import { PageHeading } from "@/components/layout/product-shell"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return (
    <div>
      <PageHeading title="Settings" description="Sign in to manage your profile, workspaces and password." />
      <CurrencyPreview />
    </div>
  )
}
