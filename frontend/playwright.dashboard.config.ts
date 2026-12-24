import { defineConfig } from "@playwright/test"

const baseURL = "http://localhost:3088"

export default defineConfig({
  testDir: "./dashboard-tests",
  timeout: 90000,
  use: { baseURL, actionTimeout: 10000 },
  projects: ["chromium", "webkit"].map(name => ({ name, use: { browserName: name as "chromium" | "webkit" } })),
  webServer: {
    command: "npm run dev -- --hostname localhost --port 3088",
    url: baseURL + "/dev/preview",
    reuseExistingServer: true,
  },
})
