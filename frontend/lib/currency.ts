/** Supported ISO 4217 currencies. All eight use two decimal minor units. */

export type SupportedCurrency = {
  code: string
  name: string
  symbol: string
  flag: string
}

export const SUPPORTED_CURRENCIES: readonly SupportedCurrency[] = [
  { code: "USD", name: "US Dollar", symbol: "$", flag: "🇺🇸" },
  { code: "INR", name: "Indian Rupee", symbol: "₹", flag: "🇮🇳" },
  { code: "EUR", name: "Euro", symbol: "€", flag: "🇪🇺" },
  { code: "GBP", name: "British Pound", symbol: "£", flag: "🇬🇧" },
  { code: "AED", name: "UAE Dirham", symbol: "د.إ", flag: "🇦🇪" },
  { code: "SGD", name: "Singapore Dollar", symbol: "S$", flag: "🇸🇬" },
  { code: "CAD", name: "Canadian Dollar", symbol: "CA$", flag: "🇨🇦" },
  { code: "AUD", name: "Australian Dollar", symbol: "A$", flag: "🇦🇺" },
]

export const DEFAULT_CURRENCY = "USD"

const CODES = new Set(SUPPORTED_CURRENCIES.map((item) => item.code))

export function normalizeCurrency(value: string | null | undefined): string | null {
  if (!value) return null
  const code = value.trim().toUpperCase()
  return CODES.has(code) ? code : null
}

export function currencyLabel(code: string): string {
  const item = SUPPORTED_CURRENCIES.find((entry) => entry.code === code)
  if (!item) return code
  return `${item.name} ${item.code} ${item.symbol}`
}

export function currencyChoice(code: string): SupportedCurrency | null {
  return SUPPORTED_CURRENCIES.find((entry) => entry.code === code) ?? null
}

const CURRENCY_OPTIONS: readonly (readonly [string, string])[] = SUPPORTED_CURRENCIES.map(
  (item) => [item.code, currencyLabel(item.code)] as const,
)

export function currencyOptions(): readonly (readonly [string, string])[] {
  return CURRENCY_OPTIONS
}

export function currencyFromProfile(saved: string | null | undefined, selected: string, dirty: boolean): string {
  if (dirty) return normalizeCurrency(selected) ?? DEFAULT_CURRENCY
  return normalizeCurrency(saved) ?? DEFAULT_CURRENCY
}
