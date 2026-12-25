/** Format integer cents without floating-point division. */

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

export function formatCents(cents: number | string, currency = "USD"): string {
  const parsed = centsToDigits(cents)
  if (!parsed || currency !== "USD") {
    return "Unavailable"
  }
  const padded = parsed.digits.padStart(3, "0")
  const whole = padded.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",")
  const fraction = padded.slice(-2)
  return `${parsed.negative ? "-" : ""}$${whole}.${fraction}`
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

export function formatKnownCents(cents: number | null | undefined, known: boolean | null | undefined): string {
  if (known === false) {
    return "Not confirmed"
  }
  if (typeof cents !== "number") {
    return "Unavailable"
  }
  return formatCents(cents)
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
