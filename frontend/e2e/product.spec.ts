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

test("landing layout stays inside a phone viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("/")
  const heading = page.getByRole("heading", { level: 1 })
  const box = await heading.boundingBox()
  expect(box).not.toBeNull()
  expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual(390)
})
