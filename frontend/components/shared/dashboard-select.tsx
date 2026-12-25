"use client"

import { Select } from "@base-ui/react/select"
import { Check, ChevronDown } from "lucide-react"

type Props = {
  id: string
  value: string
  options: readonly (readonly [string, string])[]
  disabled?: boolean
  onChange: (value: string) => void
  className?: string
}

export function DashboardSelect({ id, value, options, disabled, onChange, className }: Props) {
  return (
    <Select.Root
      items={options.map(([value, label]) => ({ value, label }))}
      disabled={disabled}
      value={value}
      onValueChange={next => { if (next !== null) onChange(next) }}
    >
      <Select.Trigger id={id} className={`flex min-h-10 min-w-0 items-center justify-between gap-2 rounded-xl border border-input bg-background/60 px-3 text-left text-sm ${className ?? ""}`}>
        <Select.Value />
        <Select.Icon><ChevronDown size={16} /></Select.Icon>
      </Select.Trigger>
      <Select.Portal>
        <Select.Positioner alignItemWithTrigger={false} sideOffset={6} collisionPadding={10} className="z-50">
          <Select.Popup className="dashboard-menu">
            <Select.List className="dashboard-options">
              {options.map(([value, label]) => (
                <Select.Item key={value} value={value}>
                  <Select.ItemText>{label}</Select.ItemText>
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
