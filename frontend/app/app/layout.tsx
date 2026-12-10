import { ProductShell } from "@/components/layout/product-shell"

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <ProductShell mode="live">{children}</ProductShell>
}
