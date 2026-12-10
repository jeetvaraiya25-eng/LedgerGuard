import { notFound } from "next/navigation"

import { CommandCenter } from "@/components/agents/command-center"

export default function Page() {
  if (process.env.NODE_ENV === "production") notFound()
  return <CommandCenter preview />
}
