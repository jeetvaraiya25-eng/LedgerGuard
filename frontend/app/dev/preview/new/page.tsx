import { notFound } from "next/navigation"

import { NewReconciliation } from "@/components/reconciliation/new-reconciliation"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return <NewReconciliation preview />
}
