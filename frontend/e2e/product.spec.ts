import { expect, test } from "@playwright/test"

test("landing page states the product and keeps sign-in", async ({ page }) => {
  await page.goto("/")
  await expect(page.getByRole("heading", { name: "Financial reconciliation that stays reliable, even when AI fails." })).toBeVisible()
  await expect(page.getByText("does not execute payments")).toBeVisible()
  await page.getByRole("link", { name: "Sign in" }).first().click()
  await expect(page).toHaveURL(/\/login$/)
})

test("the workspace requires a session", async ({ page }) => {
  await page.goto("/app")
  await expect(page).toHaveURL(/\/login\?next=%2Fapp/)
})

test("benchmark claims stay on the signed-in route", async ({ page }) => {
  await page.goto("/app/benchmarks")
  await expect(page).toHaveURL(/\/login\?next=%2Fapp%2Fbenchmarks/)
})

test("the development preview is absent from the production server", async ({ request }) => {
  const response = await request.get("/dev/preview")
  expect(response.status()).toBe(404)
})

test("landing navigation, theme, and resilience demo work", async ({ page }) => {
  await page.goto("/")
  await page.getByRole("navigation", { name: "Page sections" }).getByRole("link", { name: "Benchmarks" }).click()
  await expect(page.getByRole("heading", { name: "Measured performance. Transparent results." })).toBeVisible()
  await page.getByRole("link", { name: "Explore demo" }).first().click()
  await expect(page.locator("#demo")).toBeVisible()
  await page.getByRole("radio", { name: "Primary provider outage" }).click()
  await expect(page.getByText("not a verified live second provider")).toBeVisible()
  await page.getByRole("button", { name: /Light theme/i }).click()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await page.getByRole("link", { name: "Get started" }).first().click()
  await expect(page).toHaveURL(/\/signup$/)
})

test("landing layout stays inside representative viewports", async ({ page }) => {
  for (const width of [1440, 1280, 1024, 768, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto("/")
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)
    expect(overflow, `overflow at ${width}px`).toBe(false)
  }
})

test("landing layout stays inside a phone viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("/")
  const heading = page.getByRole("heading", { level: 1 })
  const box = await heading.boundingBox()
  expect(box).not.toBeNull()
  expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual(390)
})
