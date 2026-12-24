/**
 * The closing section's "recorded run" row.
 *
 * Every value comes from the deterministic matcher's recorded run on the synthetic v1
 * development sample, and closing.test.ts checks each one against its source:
 * - authorized by rules: docs/integrity.md ("the gate authorized 16 deterministic settlements")
 * - escalated: lib/benchmarks/recorded.ts (deterministic-v1, "14 decisions")
 * - integrity violations and unaccounted records: lib/benchmarks/recorded.ts (deterministic-v1)
 */

export type RecordedItem = { value: number; label: string }

export const recordedRow: readonly RecordedItem[] = [
  { value: 16, label: "Authorized by rules" },
  { value: 14, label: "Escalated to a person" },
  { value: 0, label: "Integrity violations" },
  { value: 0, label: "Unaccounted records" },
]

export const recordedTag = "Synthetic v1 · recorded run"

export const recordedSource = "Deterministic matcher on the 100-record synthetic v1 development sample, no model call. Not a bank result."
