import { notFound } from "next/navigation"

import { LabView } from "@/components/resilience/lab-view"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return <LabView preview />
}
