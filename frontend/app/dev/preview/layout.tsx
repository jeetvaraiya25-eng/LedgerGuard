import { notFound } from "next/navigation"

import { ProductShell } from "@/components/layout/product-shell"

export default function PreviewLayout({ children }: { children: React.ReactNode }) {
  if (process.env.NODE_ENV === "production") {
    notFound()
  }
  return <ProductShell mode="preview">{children}</ProductShell>
}
