"use client"

import { Select } from "@base-ui/react/select"
import { Check, ChevronDown } from "lucide-react"
import { useMemo, useState } from "react"

import { currencyChoice } from "@/lib/currency"

type Props = {
  id: string
  value: string
  options: readonly (readonly [string, string])[]
  disabled?: boolean
  currency?: boolean
  onChange: (value: string) => void
  className?: string
}

function CurrencyChoice({ code }: { code: string }) {
  const item = currencyChoice(code)
  if (!item) return <span>{code}</span>
  return (
    <span className="currency-choice">
      <span className="currency-flag" aria-hidden="true">{item.flag}</span>
      <span className="currency-name">{item.name}</span>
      <span className="currency-code">{item.code}</span>
      <span className="currency-symbol">{item.symbol}</span>
    </span>
  )
}

export function DashboardSelect({ id, value, options, disabled, currency, onChange, className }: Props) {
  const [open, setOpen] = useState(false)
  const items = useMemo(() => options.map(([optionValue, label]) => ({ value: optionValue, label })), [options])

  function choose(next: string) {
    if (disabled) return
    onChange(next)
    setOpen(false)
  }

  return (
    <Select.Root
      items={items}
      disabled={disabled}
      value={value}
      open={open}
      onOpenChange={setOpen}
      onValueChange={next => { if (next !== null) choose(next) }}
    >
      <Select.Trigger id={id} className={`dashboard-select-trigger flex min-h-10 min-w-0 items-center justify-between gap-2 rounded-xl border border-input bg-background/60 px-3 text-left text-sm ${className ?? ""}`}>
        <Select.Value className="dashboard-select-value">
          {currency ? <CurrencyChoice code={value} /> : null}
        </Select.Value>
        <Select.Icon><ChevronDown size={16} /></Select.Icon>
      </Select.Trigger>
      <Select.Portal>
        <Select.Positioner align="start" side="bottom" alignItemWithTrigger={false} sideOffset={6} collisionPadding={12} className="z-50">
          <Select.Popup className="dashboard-menu">
            <Select.List className="dashboard-options">
              {options.map(([optionValue, label]) => (
                <Select.Item
                  key={optionValue}
                  value={optionValue}
                  label={label}
                  onClick={() => choose(optionValue)}
                >
                  <Select.ItemText>{currency ? <CurrencyChoice code={optionValue} /> : label}</Select.ItemText>
                  <Select.ItemIndicator><Check size={16} /></Select.ItemIndicator>
                </Select.Item>
              ))}
            </Select.List>
          </Select.Popup>
        </Select.Positioner>
      </Select.Portal>
    </Select.Root>
  )
}
