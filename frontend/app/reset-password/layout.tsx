import type { Metadata, Viewport } from "next"

export const metadata: Metadata = { title: "Choose a new password" }

// Draw the glass background under the phone status bar and toolbar; content is padded by the safe areas.
export const viewport: Viewport = { viewportFit: "cover" }

export default function Layout({ children }: { children: React.ReactNode }) {
  return children
}
