import { useSyncExternalStore } from "react"

const subscribe = () => () => {}

// Server-rendered forms must wait for the submit handler before accepting input.
export function useFormReady() {
  return useSyncExternalStore(subscribe, () => true, () => false)
}
