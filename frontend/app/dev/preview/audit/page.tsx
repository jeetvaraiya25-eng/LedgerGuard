import { notFound } from "next/navigation"

import { AuditView } from "@/components/audit/audit-view"
import { previewAudit } from "@/lib/fixtures/preview-data"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return <AuditView previewItems={previewAudit} />
}
