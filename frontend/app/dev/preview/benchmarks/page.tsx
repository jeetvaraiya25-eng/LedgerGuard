import { notFound } from "next/navigation"

import { BenchmarkView } from "@/components/benchmarks/benchmark-view"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return <BenchmarkView />
}
