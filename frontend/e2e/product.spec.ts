import { expect, test } from "@playwright/test"

test("landing page states the product and keeps sign-in", async ({ page }) => {
  await page.goto("/")
  await expect(page.getByRole("heading", { level: 1, name: "Match payments. Explain the gaps." })).toBeVisible()
  await expect(page.getByText("does not execute payments")).toBeVisible()
  await page.getByRole("link", { name: "Sign in" }).first().click()
  await expect(page).toHaveURL(/\/login$/)
})

function expectSameOrigin(pageURL: string, baseURL: string) {
  expect(new URL(pageURL).origin).toBe(new URL(baseURL).origin)
}

test("the workspace requires a session", async ({ page, baseURL }) => {
  await page.goto("/app")
  await expect(page).toHaveURL(/\/login\?next=%2Fapp/)
  expectSameOrigin(page.url(), baseURL!)
})

test("benchmark claims stay on the signed-in route", async ({ page, baseURL }) => {
  await page.goto("/app/benchmarks")
  await expect(page).toHaveURL(/\/login\?next=%2Fapp%2Fbenchmarks/)
  expectSameOrigin(page.url(), baseURL!)
})

test("protected-route redirects stay on the request origin", async ({ request, baseURL }) => {
  for (const path of ["/app", "/app/settings", "/account"]) {
    const response = await request.get(path, { maxRedirects: 0 })
    expect(response.status()).toBe(307)
    const location = response.headers().location
    expect(location).toBeTruthy()
    const resolved = new URL(location, baseURL)
    expect(resolved.origin).toBe(new URL(baseURL!).origin)
    expect(resolved.pathname).toBe("/login")
  }
})

test("the development preview is absent from the production server", async ({ request }) => {
  const response = await request.get("/dev/preview")
  expect(response.status()).toBe(404)
})

test("landing navigation and resilience demo work", async ({ page }) => {
  await page.goto("/")
  await page.getByRole("navigation", { name: "Page sections" }).getByRole("link", { name: "Benchmarks" }).click()
  await expect(page.getByRole("heading", { name: "How the rules compare." })).toBeVisible()
  await page.getByRole("link", { name: "Explore demo" }).first().click()
  await expect(page.locator("#replay")).toBeInViewport()
  await page.getByRole("button", { name: "Pause case" }).click()
  await page.getByRole("link", { name: "Explore demo" }).click()
  await expect(page.locator("#replay")).toBeInViewport()
  await expect(page.getByRole("button", { name: "Pause case" })).toBeVisible()
  await page.getByRole("radio", { name: "Primary provider outage" }).click()
  await expect(page.getByText("Test details", { exact: true })).toHaveCount(0)
  await expect(page.getByText("All provider failures are simulated.", { exact: false })).toBeVisible()
  await page.getByRole("link", { name: "Get started" }).first().click()
  await expect(page).toHaveURL(/\/signup$/)
})

test("the landing page keeps one light appearance", async ({ page }) => {
  await page.addInitScript(() => window.localStorage.setItem("ledgerguard-theme", "dark"))
  await page.goto("/")
  // The stored preference still reaches the document; the landing page ignores it.
  await expect(page.locator("html")).toHaveClass(/dark/)
  await expect(page.getByRole("button", { name: /theme/i })).toHaveCount(0)
  const background = await page.locator("#top").evaluate((element) => getComputedStyle(element).backgroundColor)
  expect(background).toBe("rgb(248, 250, 252)")
})

test("sign-in keeps both provider marks and a fixed light theme", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("ledgerguard-theme", "dark"))
  await page.goto("/login")
  await expect(page.getByRole("button", { name: /theme/i })).toHaveCount(0)
  await expect(page.locator(".lg-light")).toHaveCSS("color-scheme", "light")
  for (const name of ["Continue with Google", "Continue with GitHub"]) {
    await expect(page.getByRole("button", { name }).locator("svg")).toBeVisible()
  }
  await page.setViewportSize({ width: 320, height: 680 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
})

test("landing layout stays inside representative viewports", async ({ page }) => {
  for (const width of [1440, 1280, 1212, 1120, 1024, 768, 430, 390, 375, 320]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto("/")
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)
    expect(overflow, `overflow at ${width}px`).toBe(false)
    if (width < 1120) {
      await expect(page.getByRole("button", { name: "Open navigation" })).toBeInViewport({ ratio: 1 })
    }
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

test("the reconciliation engine replay is labelled and its cases are reachable", async ({ page }) => {
  await page.goto("/")
  const section = page.locator("#product")
  await expect(section.getByRole("heading", { level: 2, name: "Three records. One decision." })).toBeAttached()
  await expect(section.getByText("Examples use sample records.")).toBeAttached()
  for (const name of ["Exact match", "Shortfall", "Ambiguous"]) {
    await expect(section.getByRole("button", { name })).toBeVisible()
  }
  // Screen readers get each decision as text; the animated diagram is hidden from them.
  await expect(section.locator("ol.sr-only li")).toHaveCount(3)
  await section.getByRole("button", { name: "Ambiguous" }).click()
  await expect(section.getByText("Review queue", { exact: false }).first()).toBeAttached()
})

test("the workflow separates rule stages from AI stages and labels the illustrative route", async ({ page }) => {
  await page.goto("/")
  const section = page.locator("#how")
  await expect(
    section.getByRole("heading", { level: 2, name: "AI when necessary. Algorithms when sufficient. Financial integrity always." }),
  ).toBeAttached()
  // The stage list is text for screen readers; the visual trace has its own controls.
  const stages = section.locator(".sr-only ol li")
  await expect(stages).toHaveCount(8)
  await expect(stages.filter({ hasText: "SHA-256 row hash" })).toHaveText(/Deterministic, no LLM tokens/)
  await expect(stages.filter({ hasText: "AI investigation" })).toHaveText(/used only for cases the rules cannot settle/)
  await expect(section.getByText("Illustrative case. Not a recorded model result.", { exact: false }).first()).toBeAttached()
  const fast = section.getByRole("button", { name: /Fast route/ })
  const ai = section.getByRole("button", { name: /Selective AI route/ })
  await expect(fast).toHaveAttribute("aria-pressed", "true")
  await ai.click()
  await expect(ai).toHaveAttribute("aria-pressed", "true")
  await expect(fast).toHaveAttribute("aria-pressed", "false")
})

test("the integrity gate lists its checks, labels illustrative cases and lets a visitor pick one", async ({ page }) => {
  await page.goto("/")
  const section = page.locator("#safety")
  await expect(section.getByRole("heading", { level: 2, name: "What stops a bad match?" })).toBeAttached()
  // The checks and case summaries remain available as text.
  await expect(section.locator(".sr-only ol li")).toHaveCount(6)
  const cases = section.locator(".sr-only ul li")
  await expect(cases).toHaveCount(4)
  await expect(cases.filter({ hasText: /^Rule settlement:/ })).toHaveText(/Recorded deterministic result/)
  await expect(cases.filter({ hasText: /^AI proposal:/ })).toHaveText(/Illustrative proposal on synthetic v1 records/)
  await expect(cases.filter({ hasText: /^AI proposal:/ })).toHaveText(/agreement is not proof/)
  const tabs = section.getByRole("group", { name: "Show a case" })
  const rule = tabs.getByRole("button", { name: /Rule settlement/ })
  const twice = tabs.getByRole("button", { name: /Counted twice/ })
  await expect(rule).toHaveAttribute("aria-pressed", "true")
  await twice.click()
  await expect(twice).toHaveAttribute("aria-pressed", "true")
  await expect(rule).toHaveAttribute("aria-pressed", "false")
  await expect(section.getByText("One failed check blocks a match, even when both agents agree.", { exact: false })).toBeAttached()
})

test("a visitor can pause, resume and replay an integrity case", async ({ page }) => {
  await page.goto("/")
  const section = page.locator("#safety")
  const twice = section.getByRole("group", { name: "Show a case" }).getByRole("button", { name: /Counted twice/ })
  await twice.scrollIntoViewIfNeeded()
  await twice.click()
  const pause = section.getByRole("button", { name: "Pause", exact: true })
  await expect(pause).toBeVisible()
  await pause.click()
  const play = section.getByRole("button", { name: "Play", exact: true })
  await expect(play).toBeVisible()
  await play.click()
  await expect(section.getByRole("button", { name: "Pause", exact: true })).toBeVisible()
  await expect(section.getByRole("button", { name: "Replay Counted twice" })).toBeVisible()
  // A picked case plays once and holds its verdict, then offers to play every case again.
  await expect(section.getByText("Rejected. Held for human review").first()).toBeVisible({ timeout: 10_000 })
  await expect(section.getByRole("button", { name: "Play all cases" })).toBeVisible({ timeout: 10_000 })
  await section.getByRole("button", { name: "Replay Counted twice" }).click()
  await expect(section.getByRole("button", { name: "Pause", exact: true })).toBeVisible()
})

test("the recovery trace follows a recorded scenario to the integrity gate", async ({ page }) => {
  await page.goto("/")
  const section = page.locator("#resilience")
  await expect(section.getByRole("heading", { name: "When AI goes offline." })).toBeAttached()
  const scenarios = section.getByRole("radiogroup", { name: "Illustrative fault scenarios" })
  await expect(scenarios.getByRole("radio")).toHaveCount(5)
  const allDown = scenarios.getByRole("radio", { name: "All providers unavailable" })
  await allDown.scrollIntoViewIfNeeded()
  await allDown.click()
  await expect(allDown).toHaveAttribute("aria-checked", "true")
  await expect(section.getByText("Rules only")).toBeVisible()
  await expect(section.getByText("Results across the 100-record sample.", { exact: false })).toBeVisible()
  await expect(section.getByText("All provider failures are simulated.", { exact: false })).toBeVisible()
  await section.locator('[class*="stage"]').first().scrollIntoViewIfNeeded()
  // A picked scenario plays once, holds at the gate, then offers to play every scenario again.
  await expect(section.getByRole("button", { name: "Play all scenarios" })).toBeVisible({ timeout: 20_000 })
  await section.getByRole("button", { name: "Replay All providers unavailable" }).click()
  await expect(section.getByRole("button", { name: "Pause", exact: true })).toBeVisible()
})

test("the benchmark cases compare the exact-match reference with the rules and name the misses", async ({ page }) => {
  await page.goto("/")
  const section = page.locator("#benchmarks")
  const scorers = section.getByRole("radiogroup", { name: "Compare scorers" })
  await expect(scorers.getByRole("radio")).toHaveCount(2)
  const exact = scorers.getByRole("radio", { name: /Exact-match reference/ })
  await exact.scrollIntoViewIfNeeded()
  await exact.click()
  await expect(exact).toHaveAttribute("aria-checked", "true")
  await expect(section.getByText("Exact-match reference, 4/25.")).toBeVisible()
  await scorers.getByRole("radio", { name: /LedgerGuard rules/ }).click()
  await expect(section.getByText("LedgerGuard rules, 22/25.")).toBeVisible()
  await expect(section.getByText("0/25", { exact: true })).toBeVisible()
  await expect(section.getByText("Wrongful auto-resolutions", { exact: false })).toBeVisible()
  await expect(section.getByText("No model calls or bank data.", { exact: false }).first()).toBeVisible()
  await expect(section.getByText("Allocation results · LedgerGuard rules")).toBeVisible()
  for (const ratio of ["76/76", "76/79", "152/155"]) await expect(section.getByText(ratio, { exact: true })).toBeVisible()
})

test("the closing section shows the recorded run and the footer keeps its links", async ({ page }) => {
  await page.goto("/")
  const closing = page.locator("section", { has: page.getByRole("heading", { name: "Reconcile your records." }) })
  await closing.scrollIntoViewIfNeeded()
  await expect(closing.getByRole("heading", { name: "Reconcile your records." })).toBeVisible()
  for (const label of ["Authorized by rules", "Escalated to a person", "Integrity violations", "Unaccounted records"]) {
    await expect(closing.getByText(label, { exact: true })).toBeVisible()
  }
  await expect(closing.getByText("Sample run")).toBeVisible()
  await expect(closing.getByText("30 decisions", { exact: false })).toBeVisible()
  await expect(closing.getByRole("link", { name: "Explore demo" })).toHaveAttribute("href", "#replay")
  await expect(closing.getByRole("link", { name: "Get started" })).toHaveAttribute("href", "/signup")
  const footer = page.getByRole("contentinfo")
  await footer.scrollIntoViewIfNeeded()
  await expect(footer.getByText("It does not execute payments.", { exact: false })).toBeVisible()
  await expect(footer.getByRole("link", { name: "GitHub repository" })).toHaveAttribute(
    "href",
    "https://github.com/jeetvaraiya25-eng/LedgerGuard",
  )
  await expect(footer.getByRole("navigation", { name: "Footer" }).getByRole("link")).toHaveCount(5)
})

test("reduced motion keeps keyboard selection stable in both radio groups", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" })
  await page.goto("/")
  await expect(page.locator("#product")).not.toHaveClass(/pinned/)
  await expect(page.locator("#hero-title span").first()).toHaveCSS("opacity", "1")
  for (const group of ["Illustrative fault scenarios", "Compare scorers"]) {
    const radios = page.getByRole("radiogroup", { name: group }).getByRole("radio")
    await radios.first().focus()
    await page.keyboard.press("Home")
    await page.keyboard.press("ArrowLeft")
    await expect(radios.last()).toBeFocused()
    await expect(radios.last()).toHaveAttribute("aria-checked", "true")
    await page.keyboard.press("ArrowRight")
    await expect(radios.first()).toBeFocused()
    await expect(radios.first()).toHaveAttribute("aria-checked", "true")
    await expect(radios.last()).toHaveAttribute("tabindex", "-1")
  }
})

test("small phone navigation clears the fixed header and supports Escape", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 })
  await page.goto("/")
  const menu = page.getByRole("button", { name: "Open navigation" })
  await menu.click()
  const nav = page.getByRole("navigation", { name: "Mobile sections" })
  await expect(nav).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(nav).toBeHidden()
  await menu.click()
  await nav.getByRole("link", { name: "Resilience" }).click()
  await expect(nav).toBeHidden()
  await expect(page).toHaveURL(/#resilience$/)
  await expect.poll(() => page.locator("#resilience").evaluate((el) => Math.round(el.getBoundingClientRect().top))).toBe(72)
})

test("the phone replay keeps the selected case on the next animation frames", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await page.goto("/")
  const choice = page.locator("#product").getByRole("button", { name: "Ambiguous" })
  await choice.click()
  await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))))
  await expect(choice).toHaveAttribute("aria-pressed", "true")
})

test("mobile match preview compares source amounts and explains the gap", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 })
  await page.goto("/")
  const preview = page.getByRole("group", { name: "Synthetic transaction preview" })
  await expect(preview.getByText("$68.00")).toHaveCount(3)
  await preview.getByRole("button", { name: "Shortfall" }).click()
  await expect(preview.getByText("$233.00")).toHaveCount(2)
  await expect(preview.getByText("$2,014.00")).toBeVisible()
  await expect(preview.getByText("Needs review")).toBeVisible()
  await expect(preview.getByText("$1,781.00 short")).toBeVisible()
  await preview.getByRole("button", { name: "Exact match" }).click()
  await expect(preview.getByText("No AI needed")).toBeVisible()
  await expect(preview.getByText("Matched by rules")).toBeVisible()
})

test("a single replay pauses, resumes, holds the decision and restarts", async ({ page }) => {
  await page.goto("/")
  const engine = page.locator("#product")
  await engine.getByRole("button", { name: "Shortfall" }).click()
  await engine.getByRole("button", { name: "Pause case" }).click()
  await engine.getByRole("button", { name: "Resume case" }).click()
  await expect(engine.getByText("INV-64208 · Nothing allocated")).toBeVisible()
  await engine.getByRole("button", { name: "Replay case" }).click()
  await expect(engine.getByRole("button", { name: "Pause case" })).toBeVisible()
})

test("the evidence follows a disputed invoice through independent checks", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" })
  await page.setViewportSize({ width: 320, height: 700 })
  await page.goto("/")
  const flow = page.locator("#how")
  const steps = flow.getByRole("group", { name: "Inspect a decision step" })
  await expect(steps.getByRole("button")).toHaveCount(2)
  await steps.getByRole("button", { name: "Integrity gate" }).click()
  await expect(flow.getByRole("heading", { name: "Authorized" })).toBeVisible()
  await flow.getByRole("button", { name: "Selective AI route" }).click()
  await expect(flow.getByText("$1,781.00", { exact: true })).toBeVisible()
  await expect(flow.getByRole("button", { name: "Pause workflow" })).toHaveCount(0)
  await steps.getByRole("button", { name: "Verifier" }).press("Enter")
  await expect(flow.getByRole("heading", { name: "Proposal supported" })).toBeVisible()
  await steps.getByRole("button", { name: "Integrity gate" }).click()
  await expect(flow.getByRole("heading", { name: "Held for human review" })).toBeVisible()
  await expect(flow.getByText(/cash cannot settle/)).toBeVisible()
  await flow.getByRole("button", { name: "Start over" }).click()
  await expect(steps.getByRole("button", { name: "Investigator" })).toHaveAttribute("aria-pressed", "true")
  expect(await flow.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true)
})

test("workflow playback pauses and advances to the gate", async ({ page }) => {
  await page.goto("/")
  const flow = page.locator("#how")
  await flow.getByRole("button", { name: "Selective AI route" }).click()
  await flow.getByRole("button", { name: "Pause workflow" }).click()
  await flow.getByRole("button", { name: "Play workflow" }).click()
  await expect(flow.getByRole("heading", { name: "Proposal supported" })).toBeVisible()
  await expect(flow.getByRole("heading", { name: "Held for human review" })).toBeVisible()
})

test("inspect individual recovery events and replay the failed call", async ({ page }) => {
  await page.goto("/")
  const trace = page.locator("#resilience")
  await trace.getByRole("radio", { name: "Provider timeout" }).click()
  const failure = trace.getByRole("button", { name: /Attempt 1 timed out/ })
  await failure.click()
  await expect(failure).toHaveAttribute("aria-pressed", "true")
  await expect(trace.getByText("No usable answer before the local deadline.")).toBeVisible()
  await trace.getByRole("button", { name: "Play", exact: true }).click()
  await expect(trace.getByRole("button", { name: /Retry with backoff/ })).toHaveAttribute("aria-pressed", "true")
})

test("the case matrix preserves selection across scorers and explains a miss", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 680 })
  await page.goto("/")
  const report = page.locator("#benchmarks")
  const grid = report.getByRole("group", { name: "Inspect synthetic cases" })
  await expect(grid.getByRole("button")).toHaveCount(25)
  await expect(grid.getByRole("button", { name: /, correct$/ })).toHaveCount(22)
  await grid.getByRole("button", { name: /Case 2,/ }).click()
  await report.getByRole("radio", { name: "Exact-match reference" }).click()
  await expect(grid.getByRole("button", { name: /, correct$/ })).toHaveCount(4)
  await expect(grid.getByRole("button", { name: /Case 2,.*miss/ })).toHaveAttribute("aria-pressed", "true")
  await report.getByRole("button", { name: "Unmatched", exact: true }).click()
  await expect(report.getByText(/Escalated as unresolved/)).toBeVisible()
  await expect(report.getByRole("radio", { name: "LedgerGuard rules" })).toHaveAttribute("aria-checked", "true")
})

test("the hero opens the selected payment in the engine and footer links return to it", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" })
  await page.goto("/")
  const preview = page.locator("#demo")
  await preview.getByRole("button", { name: "Shortfall" }).click()
  await expect(preview.getByText("INV-64208")).toBeVisible()
  await page.getByRole("link", { name: "See how it works" }).click()
  await expect(page).toHaveURL(/#product$/)
  await expect(page.locator("#product").getByRole("button", { name: "Shortfall" })).toHaveAttribute("aria-pressed", "true")
  await page.getByRole("link", { name: "Explore demo" }).click()
  await expect(page.locator("#replay")).toBeInViewport()
  await expect(page.locator("#replay").getByRole("button", { name: "Shortfall" })).toHaveAttribute("aria-pressed", "true")
  await page.getByRole("link", { name: "Back to top" }).click()
  await expect(page.getByRole("heading", { level: 1 })).toBeInViewport()
  await expect(page.locator('img[src*="sculpture"]')).toHaveCount(0)
})

test("landing sections keep a light surface and animate on entry", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" })
  await page.addInitScript(() => {
    const animate = Element.prototype.animate
    Element.prototype.animate = function (frames, options) {
      if (this.hasAttribute("data-arrive")) this.setAttribute("data-entered", "yes")
      return animate.call(this, frames, options)
    }
  })
  await page.goto("/")
  for (const selector of ["#how", "#safety", "#resilience", "#benchmarks", "section[aria-labelledby=closing-title]", "footer"]) {
    const block = page.locator(selector)
    await block.locator("[data-arrive]").first().scrollIntoViewIfNeeded()
    await expect(block.locator("[data-entered]").first()).toBeAttached()
    const color = await block.evaluate(node => getComputedStyle(node).color)
    expect(Number(color.match(/\d+/)?.[0])).toBeLessThan(60)
  }
  const heading = page.locator("#how [data-arrive]").first()
  await heading.evaluate(node => node.removeAttribute("data-entered"))
  await heading.scrollIntoViewIfNeeded()
  await expect(heading).toHaveAttribute("data-entered", "yes")
  await expect.poll(() => heading.evaluate(node => node.style.translate)).not.toBe("")
  await page.emulateMedia({ reducedMotion: "reduce" })
  await expect.poll(() => heading.evaluate(node => node.style.translate)).toBe("")
})

test("Explore demo guides visitors through the workflow and can be dismissed", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "dark" })
  await page.goto("/")
  await expect(page.locator("html")).toHaveCSS("background-color", "rgb(246, 247, 247)")
  await page.getByRole("link", { name: "Explore demo" }).click()
  const demo = page.getByRole("navigation", { name: "Product demo" })
  for (const target of ["how", "safety", "resilience", "benchmarks"]) {
    await demo.getByText("Next →").click()
    await expect(page.locator("#" + target)).toBeInViewport()
  }
  await demo.getByText("End demo").click()
  await expect(demo).toHaveCount(0)
})

test("LedgerGuard browser and home screen icons load", async ({ page, request }) => {
  const approved = {
    "icon.svg": "379192354b84b26dd5999ea9a52fe19bdfd7940ae40bc7a3d91caa68a87bd64f",
    "ledgerguard-mono-v2.png": "fd09bc963205d7ce1289a52dee43550e01dcf21b3d163336f8b50f5c061d1960",
    "apple-icon.png": "55807417ac8af3dd57a69b229c77cb157332dc43d3a918331718d0c94fd4294c",
    "favicon.ico": "287845e587d2ee3a5f1a76f9b573b6ea0c7210dc320a71e41b85df5cb3f54310",
  }
  for (const route of ["/", "/login", "/signup"]) {
    await page.goto(route)
    const icon = page.locator('link[rel~="icon"]')
    await expect(icon).toHaveCount(1)
    await expect(icon).toHaveAttribute("href", "/ledgerguard-mono-v2.png")
    await expect(page.locator('link[rel="apple-touch-icon"]')).toBeAttached()
  }
  const { createHash } = await import("node:crypto")
  for (const [file, hash] of Object.entries(approved)) {
    const response = await request.get("/" + file)
    expect(response.ok()).toBeTruthy()
    expect(response.headers()["content-type"]).toMatch(/^image\//)
    const body = await response.body()
    expect(createHash("sha256").update(body).digest("hex")).toBe(hash)
    if (file === "icon.svg") expect(body.toString()).toContain("#141B1A")
  }
})
