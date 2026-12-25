"use client"

import { useState } from "react"

import { DashboardSelect } from "@/components/shared/dashboard-select"
import { currencyOptions, DEFAULT_CURRENCY } from "@/lib/currency"
import { formatCents } from "@/lib/formatters/money"

export function CurrencyPreview() {
  const [defaultCurrency, setDefaultCurrency] = useState(DEFAULT_CURRENCY)
  const [workspaceCurrency, setWorkspaceCurrency] = useState(DEFAULT_CURRENCY)

  return (
    <div className="space-y-6">
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Currency</h2>
        <p className="text-sm leading-6 text-muted-foreground">
          Your default currency applies to new workspaces. Existing financial records are not converted or modified.
        </p>
        <label className="block text-sm font-medium" htmlFor="default-currency">Default currency</label>
        <DashboardSelect id="default-currency" className="w-full max-w-md" currency value={defaultCurrency} options={currencyOptions()} onChange={setDefaultCurrency} />
        <p className="num text-sm">Preview amount {formatCents(125000050, defaultCurrency)}</p>
      </section>
      <section className="space-y-3">
        <label className="block text-sm font-medium" htmlFor="workspace-currency">Currency for the new workspace</label>
        <DashboardSelect id="workspace-currency" className="w-full max-w-md" currency value={workspaceCurrency} options={currencyOptions()} onChange={setWorkspaceCurrency} />
        <p className="text-sm leading-6 text-muted-foreground">This currency stays with the workspace. Financial records are not converted.</p>
      </section>
    </div>
  )
}
