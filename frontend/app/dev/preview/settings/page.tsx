import { notFound } from "next/navigation"

import { PageHeading } from "@/components/layout/product-shell"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return (
    <div>
      <PageHeading title="Settings" description="Profile, workspace, and password controls require a signed-in session. This preview does not show credentials." />
      <p className="text-sm leading-6 text-muted-foreground">Appearance is the theme control in the header. Light is the default. Sign out is available from a real session menu.</p>
    </div>
  )
}
