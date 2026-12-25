import { expect, test } from "@playwright/test"

const base = "/dev/preview"
const paths = ["", "/new", "/runs", "/runs/preview-run", "/reviews", "/agents", "/resilience", "/benchmarks", "/audit", "/settings"]

for (const width of [1440, 768, 390, 320]) {
  test(`dashboard routes at ${width}px`, async ({ page }) => {
    const errors: string[] = []
    page.on("pageerror", error => errors.push(error.name))
    await page.setViewportSize({ width, height: 900 })
    await page.emulateMedia({ reducedMotion: width === 320 ? "reduce" : "no-preference" })
    for (const path of paths) {
      await page.goto(base + path, { waitUntil: "networkidle" })
      await expect(page.locator("[aria-label=Breadcrumb]")).toHaveCount(0)
      await expect(page.locator("html")).toHaveCSS("scroll-behavior", "auto")
      await expect(page.locator("main h1")).toBeVisible()
      await expect(page.getByLabel("Workspace", { exact: true })).toBeVisible()
      expect.soft(await page.evaluate(() => document.documentElement.scrollWidth), path).toBeLessThanOrEqual(width)
    }
    expect(errors).toEqual([])
  })
}

test("inspect a run and review the exception", async ({ page }) => {
  await page.goto(base)
  await page.getByRole("button", { name: "Collapse" }).click()
  await page.getByRole("button", { name: "Expand sidebar" }).click()
  await page.getByRole("link", { name: "Reconciliations", exact: true }).click()
  await page.getByLabel("Search datasets").fill("absent")
  await expect(page.getByText("No matching runs")).toBeVisible()
  await page.getByLabel("Search datasets").clear()
  await page.getByText("March demonstration").click()
  for (const name of ["Source records", "Decisions", "Investigations", "Integrity", "Timeline", "Reviews"]) {
    const tab = page.getByRole("tab", { name })
    await tab.click()
    await expect(tab).toHaveAttribute("aria-selected", "true")
    if (name === "Source records") {
      const row = page.locator("tbody button").first()
      await row.press("Enter")
      await expect(row).toHaveAttribute("aria-pressed", "true")
    }
    if (name === "Integrity") {
      await page.locator("main summary").first().click()
      await expect(page.locator("main pre").first()).toBeVisible()
    }
  }
  await page.getByText("Open review queue").click()
  await page.getByRole("button", { name: "Approved", exact: true }).click()
  await expect(page.getByText("No reviews in this filter")).toBeVisible()
  await page.getByRole("button", { name: "Open", exact: true }).click()
  await expect(page.getByRole("radio", { name: "Reject" })).not.toBeChecked()
  await expect(page.getByRole("button", { name: "Submit decision" })).toBeDisabled()
  await page.getByRole("button", { name: "Superseded", exact: true }).click()
  await expect(page.getByText("cannot authorize a settlement")).toHaveCount(1)
  await expect(page.getByRole("button", { name: "Submit decision" })).toHaveCount(0)
  await page.getByRole("button", { name: "Open", exact: true }).click()
  await page.getByRole("radio", { name: "Approve" }).check()
  await expect(page.getByLabel(/Allocation cents/)).toBeVisible()
  await page.getByLabel("Comment").fill("Review evidence first")
  await page.getByText("Submit decision").click()
  await expect(page.getByText("The preview does not submit a review.")).toBeVisible()
})

test("mobile navigation, audit, lab, profile and sample controls", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(base)
  await page.getByLabel("Open navigation").click()
  await page.getByRole("link", { name: "Audit logs" }).click()
  await expect(page.getByRole("dialog")).toBeHidden()
  await page.locator("tbody button").first().click()
  await page.getByText("Metadata").click()
  await expect(page.locator("main pre")).toBeVisible()
  await page.getByLabel("Search events").fill("absent")
  await expect(page.getByText("No audit events match")).toBeVisible()
  await page.goto(base + "/resilience")
  const trigger = page.getByRole("combobox", {name: /Fault scenario/})
  await trigger.click()
  const menu = page.locator(".dashboard-menu")
  await expect(menu).toBeVisible()
  const field = await trigger.boundingBox()
  expect((await menu.boundingBox())!.y).toBeGreaterThanOrEqual(field!.y + field!.height)
  await page.getByRole("option", {name:"Verifier failure"}).click()
  await expect(trigger).toContainText("Verifier failure")
  await trigger.click()
  await expect(menu).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(menu).toBeHidden()
  await page.getByLabel("Seed").fill("42")
  await page.getByText("Run experiment").click()
  await expect(page.getByText("Sign in to run experiments.")).toBeVisible()
  await page.goto(base + "/new")
  await page.getByText("Use sample data").click()
  await expect(page.getByText("The preview does not create a dataset.")).toBeVisible()
  await expect(page.getByRole("button", { name: /Activate to change theme/ })).toHaveCount(1)
  await expect(page.locator("header select")).toHaveCount(0)
  await page.locator("header summary").click()
  await expect(page.locator(".glass-menu")).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(page.locator(".glass-menu")).toBeHidden()
})

test("overview follows scroll and selects decision shares", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 650 })
  await page.goto(base)
  const automatic = page.getByRole("button", { name: /Automatic 1/ })
  await automatic.click()
  await expect(page.locator(".decision-ring")).toContainText("50%")
  await expect(page.locator("header")).not.toBeInViewport()
  await automatic.click()
  await expect(page.locator(".decision-ring")).toContainText("Total")
  await page.evaluate(() => window.scrollTo(0, 0))
  await expect(page.locator("header")).toBeInViewport()
})

test("overview ring stays centered and the navigation shares the page canvas", async ({ page }) => {
  for (const width of [1222, 390]) {
    await page.setViewportSize({ width, height: 850 })
    await page.goto(base)
    const ring = page.locator(".decision-ring")
    await expect(ring).toBeVisible()
    await expect(ring.locator("path[stroke-linecap=round]")).toHaveCount(2)
    expect(await ring.evaluate(node => {
      const outer = node.getBoundingClientRect()
      const inner = node.querySelector("div")!.getBoundingClientRect()
      return Math.abs(outer.width / outer.height - 1.25) < .01
        && Math.abs(inner.left + inner.width / 2 - outer.left - outer.width / 2) < 1
        && Math.abs(inner.top + inner.height / 2 - outer.top - outer.height * .625) < 1
    })).toBe(true)
    const canvas = "rgba(0, 0, 0, 0)"
    expect(await page.locator(".workspace").evaluate(el => getComputedStyle(el).backgroundColor)).toBe("rgb(244, 245, 247)")
    if (width > 1024) {
      const selected = page.locator(".workspace > aside .work-nav a[aria-current]")
      await expect(selected).toHaveCSS("color", "rgb(21, 23, 24)")
      expect(await selected.evaluate(el => getComputedStyle(el).backgroundImage)).toContain("linear-gradient")
    }
    expect(await page.locator(".workspace").evaluate(el => getComputedStyle(el, "::before").backgroundImage)).toContain("radial-gradient")
    expect(await page.locator(".workspace").evaluate(el => getComputedStyle(el, "::before").content)).toBe('""')
    await expect(page.locator("header")).toHaveCSS("background-color", canvas)
    if (width > 1024) await expect(page.locator(".workspace > aside")).toHaveCSS("background-color", canvas)
  }
})

test("workspace controls clear the reconciliation action after navigation", async ({ page }) => {
  await page.setViewportSize({ width: 1218, height: 850 })
  await page.goto(base + "/agents")
  await page.getByRole("link", { name: "Overview", exact: true }).click()
  const action = page.locator("main").getByRole("link", { name: "New reconciliation" })
  await expect(action).toBeVisible()
  for (const width of [1218, 1024, 390]) {
    await page.setViewportSize({ width, height: 850 })
    const header = await page.locator("header").boundingBox()
    const button = await action.boundingBox()
    expect(button!.y).toBeGreaterThanOrEqual(header!.y + header!.height + 8)
    await action.click({ trial: true })
  }
})

for (const width of [320, 1280]) {
  test(`dropdowns clear their fields at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 650 })
    for (const [route, id] of [["runs", "run-status"], ["audit", "audit-actor"], ["resilience", "scenario"], ["new", ""]]) {
      await page.goto(base + "/" + route)
      const trigger = page.locator(id ? "#" + id : "header details summary").last()
      await trigger.click()
      const menu = page.locator(id ? ".dashboard-menu" : "header details[open] .glass-menu")
      await expect(menu).toBeVisible()
      await expect.poll(async () => {
        const box = await menu.boundingBox()
        const field = await trigger.boundingBox()
        return !!box && !!field && box.x >= 0 && box.x + box.width <= width &&
          (box.y >= field.y + field.height || box.y + box.height <= field.y)
      }).toBe(true)
      if (id) {
        await page.getByRole("option").last().click()
        await expect(menu).toBeHidden()
      }
    }
  })
}

for (const width of [320, 390, 1280]) {
  test(`workspace tour at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 640 })
    await page.goto(base)
    const tour = page.getByRole("dialog", { name: "Workspace tour" })
    const start = async () => {
      await page.locator("header details summary").last().click()
      await page.getByRole("button", { name: "Workspace tour" }).click()
      await expect(tour.getByText("Bring in your records")).toBeVisible()
    }
    await start()
    await tour.getByText("Next").click()
    await tour.getByText("Back").click()
    await page.keyboard.press("Escape")
    await expect(tour).toBeHidden()
    await start()
    await tour.getByText("Next").click()
    await tour.getByText("Next").click()
    expect(await tour.evaluate(el => el.scrollWidth <= el.clientWidth)).toBeTruthy()
    await tour.getByRole("link", { name: "Review queue" }).click()
    await expect(page).toHaveURL(/\/reviews$/)
    await expect(tour).toBeHidden()
  })
}

test("theme switcher persists light and dark across dashboard routes", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 850 })
  await page.goto(base)
  await page.evaluate(() => window.localStorage.removeItem("ledgerguard-theme"))
  await page.reload()
  await expect(page.locator("html")).not.toHaveClass(/dark/)
  await expect(page.locator(".workspace")).toHaveCSS("background-color", "rgb(244, 245, 247)")
  expect(await page.locator(".workspace").evaluate(el => getComputedStyle(el, "::before").backgroundImage)).toContain("radial-gradient")
  const theme = page.getByRole("button", { name: /Activate to change theme/ })
  await expect(theme).toBeVisible()
  await theme.click()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await expect(page.locator(".workspace")).toHaveCSS("background-color", "rgb(16, 17, 18)")
  expect(await page.locator(".workspace").evaluate(el => getComputedStyle(el, "::before").backgroundImage)).toContain("radial-gradient")
  expect(await page.evaluate(() => window.localStorage.getItem("ledgerguard-theme"))).toBe("dark")
  await page.reload()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await expect(page.getByRole("button", { name: /Dark theme/ })).toBeVisible()
  await expect(page.locator("[data-theme-switch] svg")).toHaveCount(1)
  for (const path of paths) {
    await page.goto(base + path, { waitUntil: "networkidle" })
    await expect(page.locator("main h1")).toBeVisible()
    await expect(page.locator("html")).toHaveClass(/dark/)
    await expect(page.locator(".workspace")).toHaveCSS("background-color", "rgb(16, 17, 18)")
    expect(await page.locator(".workspace").evaluate(el => getComputedStyle(el, "::before").backgroundImage)).toContain("radial-gradient")
    await expect(page.getByRole("button", { name: /Activate to change theme/ })).toHaveCount(1)
    await expect(page.getByRole("button", { name: /System theme/ })).toHaveCount(0)
  }
  await page.getByRole("button", { name: /Activate to change theme/ }).click()
  await expect(page.locator("html")).not.toHaveClass(/dark/)
  await expect(page.getByRole("button", { name: /Light theme/ })).toBeVisible()
  expect(await page.evaluate(() => window.localStorage.getItem("ledgerguard-theme"))).toBe("light")
  expect(await page.locator(".workspace").evaluate(el => getComputedStyle(el, "::before").backgroundImage)).toContain("radial-gradient")
  await page.reload()
  await expect(page.locator("html")).not.toHaveClass(/dark/)
  await expect(page.locator(".workspace")).toHaveCSS("background-color", "rgb(244, 245, 247)")
})

test("stored system theme resolves to an explicit light or dark preference", async ({ page }) => {
  await page.addInitScript(() => window.localStorage.setItem("ledgerguard-theme", "system"))
  await page.emulateMedia({ colorScheme: "dark" })
  await page.goto(base)
  await expect(page.locator("html")).toHaveClass(/dark/)
  await expect(page.getByRole("button", { name: /Dark theme/ })).toBeVisible()
  await expect(page.getByRole("button", { name: /System theme/ })).toHaveCount(0)
  await expect.poll(() => page.evaluate(() => window.localStorage.getItem("ledgerguard-theme"))).toBe("dark")
  await page.getByRole("button", { name: /Activate to change theme/ }).click()
  await expect(page.locator("html")).not.toHaveClass(/dark/)
  expect(await page.evaluate(() => window.localStorage.getItem("ledgerguard-theme"))).toBe("light")
})

test("dropdown selected state stays readable in dark mode", async ({ page }) => {
  await page.addInitScript(() => window.localStorage.setItem("ledgerguard-theme", "dark"))
  await page.goto(base + "/resilience")
  const trigger = page.getByRole("combobox", { name: /Fault scenario/ })
  await trigger.click()
  const selected = page.getByRole("option", { name: "Rate limiting" })
  await expect(selected).toBeVisible()
  await expect(selected).toHaveAttribute("data-selected", "")
  const contrast = await selected.evaluate((node) => {
    const style = getComputedStyle(node)
    const parse = (value: string) => value.match(/\d+/g)?.slice(0, 3).map(Number) ?? [0, 0, 0]
    const luminance = (rgb: number[]) => {
      const channel = rgb.map((part) => {
        const next = part / 255
        return next <= 0.03928 ? next / 12.92 : ((next + 0.055) / 1.055) ** 2.4
      })
      return 0.2126 * channel[0] + 0.7152 * channel[1] + 0.0722 * channel[2]
    }
    const background = luminance(parse(style.backgroundColor))
    const foreground = luminance(parse(style.color))
    const lighter = Math.max(background, foreground)
    const darker = Math.min(background, foreground)
    return (lighter + 0.05) / (darker + 0.05)
  })
  expect(contrast).toBeGreaterThanOrEqual(4.5)
})

test("light outstanding card uses silver surfaces and dark mode keeps the charcoal card", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(base)
  const card = page.locator(".balances")
  await expect(card).toBeVisible()
  await expect(card.locator("strong").first()).toHaveCSS("color", "rgb(21, 23, 24)")
  await expect(card).toHaveCSS("color", "rgb(47, 55, 60)")
  expect(await card.evaluate(el => getComputedStyle(el).backgroundImage)).toContain("linear-gradient")
  expect(await card.evaluate(el => getComputedStyle(el).backgroundImage)).not.toContain("52, 115, 101")
  await expect(card.getByRole("link", { name: /Review queue/ })).toHaveCSS("color", "rgb(21, 23, 24)")
  await page.getByRole("button", { name: /Activate to change theme/ }).click()
  await expect(page.locator("html")).toHaveClass(/dark/)
  await expect(card.locator("strong").first()).toHaveCSS("color", "rgb(255, 255, 255)")
  await expect(card).toHaveCSS("color", "rgb(204, 209, 209)")
  expect(await card.evaluate(el => getComputedStyle(el).backgroundImage)).toContain("52, 115, 101")
  await expect(card.getByRole("link", { name: /Review queue/ })).toHaveCSS("color", "rgb(255, 255, 255)")
})

test("settings preview lists the eight currencies and formats INR with Indian grouping", async ({ page }) => {
  await page.goto(base + "/settings")
  await expect(page.getByText("Your default currency applies to new workspaces. Existing financial records are not converted or modified.")).toBeVisible()
  await page.getByRole("combobox", { name: "Default currency" }).click()
  await expect(page.getByRole("option", { name: /Indian Rupee/ })).toBeVisible()
  await expect(page.getByRole("option")).toHaveCount(8)
  await page.getByRole("option", { name: /Indian Rupee/ }).click()
  await expect(page.getByText("₹12,50,000.50")).toBeVisible()
  await page.getByRole("combobox", { name: "Currency for the new workspace" }).click()
  await page.getByRole("option", { name: /Euro/ }).click()
  await expect(page.getByRole("combobox", { name: "Currency for the new workspace" })).toContainText("Euro")
})

test("new reconciliation preview shows the workspace currency", async ({ page }) => {
  await page.goto(base + "/new")
  await expect(page.getByText("Workspace currency: USD. Uploaded records must use this currency. Existing records are not converted.")).toBeVisible()
})

test("sidebar navigation stays in the same shell and marks the destination immediately", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(base)
  await page.locator(".workspace").evaluate(el => { el.dataset.shellMark = "persist" })
  await page.locator("aside .work-nav").getByRole("link", { name: "Audit logs", exact: true }).click()
  await expect(page.locator("aside .work-nav a[aria-current=page]")).toHaveText("Audit logs")
  await expect(page.locator("main h1").filter({ hasText: "Audit logs" })).toBeVisible()
  expect(await page.locator(".workspace").evaluate(el => el.dataset.shellMark)).toBe("persist")
  await page.locator("aside .work-nav").getByRole("link", { name: "Settings", exact: true }).click()
  await expect(page).toHaveURL(/\/settings$/)
  expect(await page.locator(".workspace").evaluate(el => el.dataset.shellMark)).toBe("persist")
})

test("light mobile drawer keeps unselected New reconciliation readable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(base)
  await page.getByLabel("Open navigation").click()
  const item = page.locator(".workspace-drawer").getByRole("link", { name: "New reconciliation" })
  await expect(item).toBeVisible()
  await expect(item).not.toHaveAttribute("aria-current", "page")
  const contrast = await item.evaluate((node) => {
    const parse = (value: string) => value.match(/\d+/g)?.slice(0, 3).map(Number) ?? [0, 0, 0]
    const luminance = (rgb: number[]) => {
      const channel = rgb.map((part) => {
        const next = part / 255
        return next <= 0.03928 ? next / 12.92 : ((next + 0.055) / 1.055) ** 2.4
      })
      return 0.2126 * channel[0] + 0.7152 * channel[1] + 0.0722 * channel[2]
    }
    const color = luminance(parse(getComputedStyle(node).color))
    const background = luminance(parse(getComputedStyle(node.closest(".workspace-drawer")!).backgroundColor))
    const lighter = Math.max(color, background)
    const darker = Math.min(color, background)
    return (lighter + 0.05) / (darker + 0.05)
  })
  expect(contrast).toBeGreaterThanOrEqual(4.5)
})

const currencyCases = [
  { code: "USD", amount: "$1,250,000.50", record: "$50.00", review: "$60.00" },
  { code: "INR", amount: "₹35,00,04,000.00", record: "₹50.00", review: "₹60.00" },
  { code: "EUR", amount: "€1,250.50", record: "€50.00", review: "€60.00" },
  { code: "GBP", amount: "£9,800,000.75", record: "£50.00", review: "£60.00" },
  { code: "AED", amount: "د.إ\u200E1,250,000.50", record: "د.إ\u200E50.00", review: "د.إ\u200E60.00" },
  { code: "SGD", amount: "S$1,250,000.50 SGD", record: "S$50.00 SGD", review: "S$60.00 SGD" },
  { code: "CAD", amount: "CA$1,250,000.50 CAD", record: "CA$50.00 CAD", review: "CA$60.00 CAD" },
  { code: "AUD", amount: "A$1,250,000.50 AUD", record: "A$50.00 AUD", review: "A$60.00 AUD" },
] as const

async function assertOverviewLayout(page: import("@playwright/test").Page, { expanded = false }: { expanded?: boolean } = {}) {
  const card = page.locator(".balances")
  await expect(card).toBeVisible()
  const report = await card.evaluate((node) => {
    const cardBox = node.getBoundingClientRect()
    const metrics = [...node.querySelectorAll(".balance-metric")].map((metric) => {
      const label = metric.querySelector(".balance-label")
      const amount = metric.querySelector("strong")
      const labelBox = label?.getBoundingClientRect()
      const amountBox = amount?.getBoundingClientRect()
      const amountStyle = amount ? getComputedStyle(amount) : null
      const range = document.createRange()
      if (amount) range.selectNodeContents(amount)
      const textBox = amount ? range.getBoundingClientRect() : null
      const metricBox = metric.getBoundingClientRect()
      return {
        width: metricBox.width,
        metricRight: metricBox.right,
        labelWidth: labelBox?.width ?? 0,
        labelHeight: labelBox?.height ?? 0,
        amountWidth: amountBox?.width ?? 0,
        amountHeight: amountBox?.height ?? 0,
        amountText: amount?.textContent ?? "",
        fontSize: amountStyle ? Number.parseFloat(amountStyle.fontSize) : 0,
        whiteSpace: amountStyle?.whiteSpace ?? "",
        textLeft: textBox?.left ?? 0,
        textRight: textBox?.right ?? 0,
        textTop: textBox?.top ?? 0,
        scrollOverflow: amount ? amount.scrollWidth - amount.clientWidth : 0,
      }
    })
    const overlaps = metrics.some((metric, index) => {
      const current = node.querySelectorAll(".balance-metric")[index]?.querySelector("strong")?.getBoundingClientRect()
      const next = node.querySelectorAll(".balance-metric")[index + 1]?.querySelector("strong")?.getBoundingClientRect()
      if (!current || !next) return false
      const sameRow = Math.abs(current.top - next.top) < 8
      return sameRow && current.right > next.left + 1
    })
    return {
      cardWidth: cardBox.width,
      cardHeight: cardBox.height,
      columns: getComputedStyle(node).gridTemplateColumns,
      overflowWrap: getComputedStyle(node).overflowWrap,
      pageOverflow: document.documentElement.scrollWidth - window.innerWidth,
      metrics,
      overlaps,
    }
  })
  expect(report.cardWidth).toBeGreaterThan(280)
  // Opened calculation notes make the card taller by design; the height cap applies to the collapsed card.
  if (!expanded) expect(report.cardHeight).toBeLessThan(560)
  expect(report.pageOverflow).toBeLessThanOrEqual(1)
  expect(report.overlaps).toBe(false)
  expect(report.overflowWrap).not.toBe("anywhere")
  for (const metric of report.metrics) {
    expect(metric.width).toBeGreaterThan(140)
    expect(metric.labelWidth).toBeGreaterThan(72)
    expect(metric.labelHeight).toBeLessThan(36)
    expect(metric.amountHeight).toBeLessThan(metric.fontSize * 1.8)
    expect(metric.amountWidth).toBeGreaterThan(48)
    expect(metric.whiteSpace).toBe("nowrap")
    expect(metric.amountText.length).toBeGreaterThan(3)
    expect(metric.textRight).toBeLessThanOrEqual(metric.metricRight - 4)
    expect(metric.scrollOverflow).toBeLessThanOrEqual(1)
  }
  for (let index = 1; index < report.metrics.length; index += 1) {
    const previous = report.metrics[index - 1]
    const current = report.metrics[index]
    if (Math.abs(previous.textTop - current.textTop) < 8) {
      expect(current.textLeft - previous.textRight).toBeGreaterThanOrEqual(8)
    }
  }
}

async function assertAmountOrder(page: import("@playwright/test").Page, selector: string) {
  const order = await page.locator(selector).first().evaluate((node) => {
    const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT)
    const chars: { ch: string; left: number }[] = []
    let current: Node | null
    while ((current = walker.nextNode())) {
      const value = current.textContent ?? ""
      for (let index = 0; index < value.length; index += 1) {
        const range = document.createRange()
        range.setStart(current, index)
        range.setEnd(current, index + 1)
        chars.push({ ch: value[index], left: range.getBoundingClientRect().left })
      }
    }
    const symbol = chars.find((item) => item.ch === "د")
    const digit = chars.find((item) => /[0-9]/.test(item.ch))
    const text = node.textContent ?? ""
    if (!symbol || !digit) return { ok: false, text }
    return { ok: digit.left > symbol.left + 1, text, symbolLeft: symbol.left, digitLeft: digit.left }
  })
  expect(order.ok, JSON.stringify(order)).toBe(true)
}

for (const width of [1920, 1440, 1280, 1024, 768, 390]) {
  test(`overview amounts stay horizontal at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 980 })
    await page.goto(base + "?currency=INR&scale=large")
    await expect(page.locator(".balances strong").first()).toHaveText("₹35,00,04,000.00")
    await assertOverviewLayout(page)
    await page.getByRole("button", { name: /Activate to change theme|Change theme/ }).click()
    await assertOverviewLayout(page)
  })
}

test("eight currency overviews keep formatted amounts readable", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  for (const item of currencyCases) {
    await page.goto(`${base}?currency=${item.code}&scale=large`)
    await expect(page.locator(".balances strong").first()).toHaveText(item.amount)
    await assertOverviewLayout(page)
    if (item.code === "AED") await assertAmountOrder(page, ".balances strong")
    await page.goto(`${base}/runs/preview-run?currency=${item.code}`)
    await page.getByRole("tab", { name: "Source records" }).click()
    await expect(page.locator(".num").first()).toHaveText(item.record)
    if (item.code === "AED") await assertAmountOrder(page, ".num")
    await page.goto(`${base}/reviews?currency=${item.code}`)
    await expect(page.locator(".num").first()).toHaveText(item.review)
    if (item.code === "AED") await assertAmountOrder(page, ".num")
  }
})

for (const width of [1024, 390]) {
  test(`long currency amounts stay horizontal at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 980 })
    for (const item of currencyCases) {
      await page.goto(`${base}?currency=${item.code}&scale=large`)
      await expect(page.locator(".balances strong").first()).toHaveText(item.amount)
      await assertOverviewLayout(page)
      if (item.code === "AED") await assertAmountOrder(page, ".balances strong")
    }
  })
}

// The overview once collapsed into letter-by-letter columns after opening a calculation note in INR.
for (const width of [1440, 1024, 390]) {
  test(`opened calculation notes keep amounts horizontal in every currency at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 980 })
    for (const item of currencyCases) {
      for (const scale of ["", "&scale=large"]) {
        await page.goto(`${base}?currency=${item.code}${scale}`)
        const summaries = page.locator(".balances details summary")
        await expect(summaries).toHaveCount(4)
        for (let index = 0; index < 4; index += 1) await summaries.nth(index).click()
        await expect(page.locator(".balances details[open]")).toHaveCount(4)
        await assertOverviewLayout(page, { expanded: true })
        const narrow = await page.locator(".balances").evaluate((node) =>
          [...node.querySelectorAll("p, span, strong, summary")].filter((element) => {
            const box = element.getBoundingClientRect()
            return element.textContent?.trim() && box.width > 0 && box.width < 40 && box.height > 60
          }).length,
        )
        expect(narrow, `${item.code}${scale}`).toBe(0)
        expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1)
      }
    }
  })
}

test("unknown overview amounts stay labeled and readable", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 900 })
  await page.goto(base + "?currency=INR&scale=unknown")
  await expect(page.getByText("Confirmed outstanding excludes unconfirmed cases.")).toBeVisible()
  await expect(page.getByText("Not a confirmed loss.")).toBeVisible()
  await assertOverviewLayout(page)
  await page.goto(base + "?currency=GBP&scale=unavailable")
  await expect(page.locator(".balances strong").first()).toHaveText("Unavailable")
  await assertOverviewLayout(page)
})

test("currency selector keeps order, alignment, and keyboard choice", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto(base + "/settings")
  const trigger = page.getByRole("combobox", { name: "Default currency" })
  const expected = ["USD", "INR", "EUR", "GBP", "AED", "SGD", "CAD", "AUD"]
  for (const code of expected) {
    await trigger.click()
    const options = page.getByRole("option")
    await expect(options).toHaveCount(8)
    const labels = await options.evaluateAll((nodes) => nodes.map((node) => node.querySelector(".currency-code")?.textContent ?? ""))
    expect(labels).toEqual(expected)
    const boxes = await options.evaluateAll((nodes) => nodes.map((node) => {
      const box = node.getBoundingClientRect()
      const parts = [...node.querySelectorAll(".currency-flag, .currency-name, .currency-code, .currency-symbol")].map((part) => part.getBoundingClientRect())
      return { top: box.top, bottom: box.bottom, left: box.left, width: box.width, parts: parts.map((part) => part.left) }
    }))
    for (let index = 1; index < boxes.length; index += 1) {
      expect(boxes[index].top).toBeGreaterThanOrEqual(boxes[index - 1].bottom - 1)
      expect(boxes[index].parts[0]).toBeCloseTo(boxes[0].parts[0], 0)
    }
    const menu = page.locator(".dashboard-menu")
    const menuBox = await menu.boundingBox()
    const triggerBox = await trigger.boundingBox()
    expect(menuBox && triggerBox && Math.abs(menuBox.x - triggerBox.x) < 24).toBeTruthy()
    await page.getByRole("option", { name: new RegExp(code) }).click()
    await expect(page.locator(".dashboard-menu")).toBeHidden()
    await expect(trigger).toContainText(code)
  }
  await trigger.click()
  await page.getByRole("option", { name: /US Dollar/ }).click()
  await trigger.focus()
  await page.keyboard.press("Enter")
  await expect(page.getByRole("option")).toHaveCount(8)
  await expect(page.getByRole("option", { name: /US Dollar/ })).toHaveAttribute("data-highlighted", "")
  await page.keyboard.press("ArrowDown")
  await expect(page.getByRole("option", { name: /Indian Rupee/ })).toHaveAttribute("data-highlighted", "")
  await page.keyboard.press("Enter")
  await expect(trigger).toContainText("INR")
  await page.getByRole("button", { name: /Activate to change theme|Change theme/ }).click()
  await trigger.click()
  await expect(page.getByRole("option")).toHaveCount(8)
  await page.keyboard.press("Escape")
})

test("collapsed sidebar keeps overview amounts aligned", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(base + "?currency=INR&scale=large")
  await page.getByRole("button", { name: "Collapse" }).click()
  await assertOverviewLayout(page)
  await page.reload()
  await expect(page.locator(".balances strong").first()).toHaveText("₹35,00,04,000.00")
  await assertOverviewLayout(page)
})

test.describe("phone touch navigation", () => {
  test.use({ isMobile: true, hasTouch: true, viewport: { width: 375, height: 667 } })
  test("finish the tour and open uploads in landscape", async ({ page }) => {
    await page.goto(base)
    await page.locator("header details summary").last().tap()
    await page.getByRole("button", { name: "Workspace tour" }).tap()
    const dialog = page.getByRole("dialog", { name: "Workspace tour" })
    await dialog.getByText("Next").tap()
    await page.setViewportSize({ width: 667, height: 375 })
    await dialog.getByText("Next").tap()
    await dialog.getByText("Done").tap()
    await expect(dialog).toBeHidden()
    await page.getByLabel("Open navigation").tap()
    await page.getByRole("dialog").getByRole("link", { name: "New reconciliation" }).tap()
    await expect(page.locator("#dataset-name")).toBeVisible()
  })
})
