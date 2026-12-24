import { createContext } from "react"

// The initial shell can render navigation before the dynamic run URL resolves.
export const DashboardPath = createContext("/app")
