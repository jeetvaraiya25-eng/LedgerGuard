"use client"

import { useSyncExternalStore } from "react"

import { OverviewView } from "@/components/dashboard/overview-view"
import { previewSummaryFor } from "@/lib/fixtures/preview-data"

function subscribe() {
  return () => {}
}

function previewKey() {
  const params = new URLSearchParams(window.location.search)
  return `${params.get("currency") ?? ""}|${params.get("scale") ?? ""}`
}

export function PreviewOverview() {
  const key = useSyncExternalStore(subscribe, previewKey, () => "|")
  const [currency, scale] = key.split("|")
  return <OverviewView previewSummary={previewSummaryFor(currency || null, scale || null)} />
}
