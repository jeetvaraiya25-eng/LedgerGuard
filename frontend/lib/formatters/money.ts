/** Format integer minor units without floating-point division. */

const DEFAULT_CURRENCY = "USD"
const SYMBOLS: Record<string, string> = {
  USD: "$",
  INR: "₹",
  EUR: "€",
  GBP: "£",
  AED: "د.إ",
  SGD: "S$",
  CAD: "CA$",
  AUD: "A$",
}

function normalizeCurrency(value: string | null | undefined): string | null {
  if (!value) return null
  const code = value.trim().toUpperCase()
  return code in SYMBOLS ? code : null
}

const SAFE = 9_007_199_254_740_991

export function centsToDigits(cents: number | string): { negative: boolean; digits: string } | null {
  const raw = typeof cents === "number" ? (Number.isSafeInteger(cents) ? String(cents) : "") : cents.trim()
  if (!/^-?\d+$/.test(raw)) {
    return null
  }
  if (typeof cents === "number" && Math.abs(cents) > SAFE) {
    return null
  }
  const negative = raw.startsWith("-")
  const digits = (negative ? raw.slice(1) : raw).replace(/^0+(?=\d)/, "")
  return { negative, digits: digits.length > 0 ? digits : "0" }
}

function groupWestern(whole: string): string {
  return whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",")
}

function groupIndian(whole: string): string {
  if (whole.length <= 3) {
    return whole
  }
  const last3 = whole.slice(-3)
  const rest = whole.slice(0, -3)
  return `${rest.replace(/\B(?=(\d{2})+(?!\d))/g, ",")},${last3}`
}

export function formatCents(cents: number | string, currency = DEFAULT_CURRENCY): string {
  const parsed = centsToDigits(cents)
  const code = normalizeCurrency(currency)
  if (!parsed || !code) {
    return "Unavailable"
  }
  const padded = parsed.digits.padStart(3, "0")
  const wholeDigits = padded.slice(0, -2)
  const whole = code === "INR" ? groupIndian(wholeDigits) : groupWestern(wholeDigits)
  const fraction = padded.slice(-2)
  const symbol = SYMBOLS[code] ?? code
  // Arabic letters make the following digits reorder to the left of the symbol.
  // A left-to-right mark keeps the dirham sign before the amount without changing the value.
  const amount = `${symbol}${code === "AED" ? "\u200E" : ""}${whole}.${fraction}`
  const labeled = code === "USD" || code === "INR" || code === "EUR" || code === "GBP" || code === "AED" ? amount : `${amount} ${code}`
  return `${parsed.negative ? "-" : ""}${labeled}`
}

export function formatCount(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isSafeInteger(value)) {
    return "Unavailable"
  }
  return value.toLocaleString("en-US")
}

export function formatPercentRatio(numerator: number, denominator: number): string {
  if (!Number.isSafeInteger(numerator) || !Number.isSafeInteger(denominator) || denominator <= 0) {
    return "Unavailable"
  }
  const scaled = Math.round((numerator * 1000) / denominator)
  const whole = Math.floor(scaled / 10)
  const tenth = scaled % 10
  return `${whole}.${tenth}%`
}

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return "Not recorded"
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return "Not recorded"
  }
  // Browser ICU versions differ on separators. Keep server and client text identical.
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
  const time = date.toISOString().split("T")[1].slice(0, 5)
  return `${date.getUTCDate()} ${months[date.getUTCMonth()]} ${date.getUTCFullYear()}, ${time} UTC`
}

export function formatTimestampPrecise(value: string | null | undefined): string {
  if (!value) {
    return "Not recorded"
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return "Not recorded"
  }
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
  const time = date.toISOString().split("T")[1].slice(0, 8)
  return `${date.getUTCDate()} ${months[date.getUTCMonth()]} ${date.getUTCFullYear()}, ${time} UTC`
}

export function formatKnownCents(
  cents: number | null | undefined,
  known: boolean | null | undefined,
  currency = DEFAULT_CURRENCY,
): string {
  if (known === false) {
    return "Not confirmed"
  }
  if (typeof cents !== "number") {
    return "Unavailable"
  }
  return formatCents(cents, currency)
}

export function formatDurationMs(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0) {
    return "Unavailable"
  }
  if (value < 1000) {
    return `${value.toFixed(1)} ms`
  }
  return `${(value / 1000).toFixed(2)} s`
}
