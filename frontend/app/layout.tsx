import type { Metadata } from "next"
import { Geist, Geist_Mono } from "next/font/google"

import { ThemeProvider } from "@/components/theme-provider"

import "./globals.css"

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
})

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
})

const description =
  "LedgerGuard reconciles bank statements, ledgers, and invoices with deterministic matching, a separate verifier, an integrity gate, and human review."

export const metadata: Metadata = {
  metadataBase: new URL("https://ledgerguard-snowy.vercel.app"),
  title: { default: "LedgerGuard", template: "%s · LedgerGuard" },
  openGraph: { type: "website", siteName: "LedgerGuard", title: "LedgerGuard", description },
  twitter: { card: "summary_large_image", title: "LedgerGuard", description },
  icons: {
    apple: [{ url: "/apple-icon.png", sizes: "180x180", type: "image/png" }],
    icon: [{ url: "/ledgerguard-mono-v2.png", type: "image/png", sizes: "32x32" }],
  },
  description,
}

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full bg-background text-foreground">
        <ThemeProvider>{children}</ThemeProvider>
      </body>
    </html>
  )
}
