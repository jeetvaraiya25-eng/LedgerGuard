import type { Metadata } from "next"

import { ProductShell } from "@/components/layout/product-shell"

export const metadata: Metadata = { title: "Workspace" }

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <ProductShell mode="live">{children}</ProductShell>
}
