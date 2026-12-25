import { expect, test, type Page, type Route } from "@playwright/test"

const fakeUserId = "11111111-1111-4111-8111-111111111111"

function textbox(page: Page, name: string) {
  return page.getByRole("textbox", { name, exact: true })
}

function alert(page: Page) {
  return page.locator("p[role='alert']")
}

async function fulfillJson(route: Route, status: number, body: unknown) {
  await route.fulfill({
    status,
    contentType: "application/json",
    body: JSON.stringify(body),
  })
}

async function mockSupabase(page: Page, handler: (route: Route, url: URL) => Promise<void>) {
  await page.route("**/*supabase.co/**", async (route) => {
    await handler(route, new URL(route.request().url()))
  })
}

test("public auth pages and the protected account route", async ({ page }) => {
  await page.goto("/")
  await page.getByRole("link", { name: "Sign in" }).first().click()
  await expect(page).toHaveURL(/\/login$/)
  await page.getByRole("link", { name: "Create an account" }).click()
  await expect(page).toHaveURL(/\/signup$/)
  await page.goto("/forgot-password")
  await expect(page.getByRole("heading", { name: "Reset your password" })).toBeVisible()
  await page.goto("/account")
  await expect(page).toHaveURL(/\/login\?next=%2Faccount/)
  expect(new URL(page.url()).pathname).toBe("/login")
})

test("signup validation blocks a short password and a mismatch", async ({ page }) => {
  await page.goto("/signup")
  await textbox(page, "Email").fill("not-an-email")
  await textbox(page, "Password").fill("short-pass")
  await textbox(page, "Confirm password").fill("short-pass")
  await page.getByRole("button", { name: "Create account" }).click()
  await expect(alert(page)).toContainText("Enter a valid email address.")

  await textbox(page, "Email").fill("person@example.com")
  await textbox(page, "Password").fill("short-pass")
  await page.getByRole("button", { name: "Create account" }).click()
  await expect(alert(page)).toContainText("Use at least 12 characters.")

  await textbox(page, "Password").fill("correct-horse-1")
  await textbox(page, "Confirm password").fill("correct-horse-2")
  await page.getByRole("button", { name: "Create account" }).click()
  await expect(alert(page)).toContainText("Those passwords do not match.")
})

test("password visibility toggles without clearing or submitting", async ({ page }) => {
  await page.goto("/login")
  const password = textbox(page, "Password")
  await password.fill("correct-horse-1")
  await page.getByRole("button", { name: "Show Password" }).click()
  await expect(password).toHaveAttribute("type", "text")
  await expect(password).toHaveValue("correct-horse-1")
  await expect(page).toHaveURL(/\/login/)
  await page.getByRole("button", { name: "Hide Password" }).click()
  await expect(password).toHaveAttribute("type", "password")
  await expect(password).toHaveValue("correct-horse-1")
})

test("login layout stays inside a narrow viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("/login")
  const button = page.getByRole("button", { name: "Sign in" })
  await expect(button).toBeVisible()
  const box = await button.boundingBox()
  expect(box).not.toBeNull()
  expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual(390)
})

test("duplicate signup does not claim that a confirmation email was sent", async ({ page }) => {
  await mockSupabase(page, async (route, url) => {
    if (url.pathname.endsWith("/signup")) {
      await fulfillJson(route, 200, {
        user: { id: fakeUserId, identities: [], email: "person@example.com" },
        session: null,
      })
      return
    }
    await fulfillJson(route, 200, {})
  })
  await page.goto("/signup")
  await textbox(page, "Email").fill("person@example.com")
  await textbox(page, "Password").fill("correct-horse-1")
  await textbox(page, "Confirm password").fill("correct-horse-1")
  await page.getByRole("button", { name: "Create account" }).click()
  await expect(page.getByText("Check your email and open the confirmation link if one arrives.")).toBeVisible()
  await expect(page.getByRole("button", { name: "Resend confirmation email" })).toBeVisible()
})

test("an unconfirmed sign-in explains the block and offers a resend", async ({ page }) => {
  await mockSupabase(page, async (route, url) => {
    if (url.pathname.endsWith("/token")) {
      await fulfillJson(route, 400, {
        code: "email_not_confirmed",
        error_code: "email_not_confirmed",
        msg: "Email not confirmed",
      })
      return
    }
    await fulfillJson(route, 200, {})
  })
  await page.goto("/login")
  await textbox(page, "Email").fill("person@example.com")
  await textbox(page, "Password").fill("correct-horse-1")
  await page.getByRole("button", { name: "Sign in" }).click()
  await expect(alert(page)).toContainText("Confirm your email before signing in.")
  await expect(page.getByRole("button", { name: "Resend confirmation email" })).toBeVisible()
  await expect(page).toHaveURL(/\/login/)
})

test("a resend rate limit does not claim that a message was sent", async ({ page }) => {
  await mockSupabase(page, async (route, url) => {
    if (url.pathname.endsWith("/signup")) {
      await fulfillJson(route, 200, { user: { id: fakeUserId, identities: [] }, session: null })
      return
    }
    if (url.pathname.endsWith("/resend")) {
      await fulfillJson(route, 429, {
        code: "over_email_send_rate_limit",
        msg: "For security purposes, you can only request this after 20 seconds.",
      })
      return
    }
    await fulfillJson(route, 200, {})
  })
  await page.goto("/signup")
  await textbox(page, "Email").fill("person@example.com")
  await textbox(page, "Password").fill("correct-horse-1")
  await textbox(page, "Confirm password").fill("correct-horse-1")
  await page.getByRole("button", { name: "Create account" }).click()
  await page.getByRole("button", { name: "Resend confirmation email" }).click()
  await expect(alert(page)).toContainText("No message was sent.")
})

test("signup shows a loading label while the request is open", async ({ page }) => {
  await mockSupabase(page, async (route, url) => {
    if (url.pathname.endsWith("/signup")) {
      await new Promise((resolve) => setTimeout(resolve, 600))
      await fulfillJson(route, 200, {
        user: { id: fakeUserId, identities: [{ provider: "email" }] },
        session: null,
      })
      return
    }
    await fulfillJson(route, 200, {})
  })
  await page.goto("/signup")
  await textbox(page, "Email").fill("person@example.com")
  await textbox(page, "Password").fill("correct-horse-1")
  await textbox(page, "Confirm password").fill("correct-horse-1")
  await page.getByRole("button", { name: "Create account" }).click()
  await expect(page.getByRole("button", { name: "Working…" })).toBeVisible()
  await expect(page.getByText("Check your email and open the confirmation link")).toBeVisible()
})

for (const provider of ["Google", "GitHub"]) {
  for (const path of ["/login", "/signup"]) {
    test(`${provider} starts PKCE from ${path}`, async ({ page }) => {
      await mockSupabase(page, route => route.fulfill({ status: 200, contentType: "text/html", body: "<title>stopped</title>" }))
      await page.goto(path)
      const origin = new URL(page.url()).origin
      const start = page.waitForRequest(request => request.url().includes("/authorize"))
      await page.getByRole("button", { name: "Continue with " + provider }).click()
      const params = new URL((await start).url()).searchParams
      expect(params.get("provider")).toBe(provider.toLowerCase())
      expect(params.get("redirect_to")).toContain(`${origin}/auth/callback`)
      expect(params.get("code_challenge_method")?.toLowerCase()).toBe("s256")
      expect(Boolean(params.get("code_challenge"))).toBe(true)
    })
  }
}

test("session POST redirects as GET and rejects cross-origin requests", async ({ request, baseURL }) => {
  const response = await request.post("/auth/session", { headers: { Origin: "https://example.invalid" }, form: {}, maxRedirects: 0 })
  expect(response.status()).toBe(303)
  const location = response.headers().location
  expect(location).toContain("/login?error=verify")
  expect(new URL(location, baseURL).origin).toBe(new URL(baseURL!).origin)
})

test("wrong recovery type and expired links cannot start a reset", async ({ page }) => {
  await page.goto("/reset-password?token_hash=fixture&type=signup")
  await expect(page).toHaveURL(/forgot-password.*missing/)
  await mockSupabase(page, route => fulfillJson(route, 403, { error_code: "otp_expired", msg: "Expired" }))
  await page.goto("/reset-password?token_hash=fixture&type=recovery")
  await expect(page).toHaveURL(/forgot-password.*consumed/)
  await expect(alert(page)).toContainText("expired")
})

test("cancelled provider and consumed confirmation links are explained", async ({ page, baseURL }) => {
  await page.goto("/auth/callback?error=access_denied")
  await expect(page).toHaveURL(/error=cancelled/)
  expect(new URL(page.url()).origin).toBe(new URL(baseURL!).origin)
  await expect(alert(page)).toContainText("cancelled")

  await page.goto("/auth/confirm?error=access_denied&error_code=otp_expired")
  await expect(page).toHaveURL(/error=consumed/)
  expect(new URL(page.url()).origin).toBe(new URL(baseURL!).origin)
  await expect(alert(page)).toContainText("already used")
  await expect(page.getByRole("button", { name: "Resend confirmation email" })).toBeVisible()

  await page.goto("/auth/confirm")
  await expect(page).toHaveURL(/error=missing/)
  expect(new URL(page.url()).origin).toBe(new URL(baseURL!).origin)
  const text = await page.locator("body").innerText()
  expect(text).not.toContain("token_hash")
})

test("a password grant stores a session cookie and a fake token is still rejected", async ({ page }) => {
  await mockSupabase(page, async (route, url) => {
    if (url.pathname.endsWith("/token")) {
      await fulfillJson(route, 200, {
        access_token: "test.header.signature",
        refresh_token: "test-refresh",
        expires_in: 3600,
        token_type: "bearer",
        user: {
          id: fakeUserId,
          aud: "authenticated",
          role: "authenticated",
          email: "person@example.com",
          app_metadata: {},
          user_metadata: {},
        },
      })
      return
    }
    if (url.pathname.endsWith("/user")) {
      await fulfillJson(route, 200, {
        id: fakeUserId,
        aud: "authenticated",
        email: "person@example.com",
        app_metadata: {},
        user_metadata: {},
      })
      return
    }
    await fulfillJson(route, 401, { message: "invalid" })
  })
  await page.goto("/login")
  await textbox(page, "Email").fill("person@example.com")
  await textbox(page, "Password").fill("correct-horse-1")
  const posted = page.waitForRequest((request) => new URL(request.url()).pathname === "/auth/session" && request.method() === "POST")
  await page.getByRole("button", { name: "Sign in" }).click()
  const request = await posted
  const body = request.postData() ?? ""
  expect(body.includes("access_token=")).toBe(true)
  expect(body.includes("refresh_token=")).toBe(true)
  expect(body.includes("eyJ")).toBe(false)
  await expect(page).toHaveURL(/error=verify/)
  await expect(alert(page)).toContainText("could not be verified")
  await expect(page).not.toHaveURL(/\/account/)
  const cookies = await page.context().cookies()
  const authCookies = cookies
    .filter((cookie) => cookie.name.includes("auth-token") && !cookie.name.includes("code-verifier"))
    .map((cookie) => ({
      secure: cookie.secure,
      sameSite: cookie.sameSite,
      path: cookie.path,
      httpOnly: cookie.httpOnly,
      domain: cookie.domain,
      hasValue: cookie.value.length > 0,
    }))
  expect(authCookies.length).toBeGreaterThan(0)
  expect(authCookies.every((cookie) => cookie.secure === false && cookie.sameSite === "Lax" && cookie.path === "/" && cookie.httpOnly === false && cookie.domain === "localhost" && cookie.hasValue)).toBe(true)
})

test("a small attempt cookie without a session cookie explains the missing session", async ({ page }) => {
  await page.context().addCookies([
    {
      name: "lg-auth-check",
      value: "1",
      domain: "localhost",
      path: "/",
      sameSite: "Lax",
      expires: Math.floor(Date.now() / 1000) + 120,
    },
  ])
  await page.goto("/account")
  await expect(page).toHaveURL(/error=session/)
  await expect(alert(page)).toContainText("Allow cookies")
  await expect(page).not.toHaveURL(/\/account/)
})

test("an auth cookie that the server cannot verify does not open the account page", async ({ page }) => {
  await page.context().addCookies([
    {
      name: "sb-example-auth-token",
      value: "base64-not-a-session",
      domain: "localhost",
      path: "/",
      sameSite: "Lax",
      expires: Math.floor(Date.now() / 1000) + 3600,
    },
  ])
  await page.goto("/account")
  await expect(page).toHaveURL(/error=verify/)
  await expect(page).not.toHaveURL(/\/account$/)
})

test("recovery failure and an unauthenticated profile request stay safe", async ({ page, request }) => {
  await page.goto("/forgot-password")
  await textbox(page, "Email").fill("not-an-email")
  await page.getByRole("button", { name: "Send recovery email" }).click()
  await expect(alert(page)).toContainText("Enter a valid email address.")

  await mockSupabase(page, async (route) => {
    await fulfillJson(route, 500, { message: "provider unavailable" })
  })
  await textbox(page, "Email").fill("person@example.com")
  await page.getByRole("button", { name: "Send recovery email" }).click()
  await expect(alert(page)).toContainText("could not be sent")
  await expect(page.getByText("a recovery message has been sent")).toHaveCount(0)

  const response = await request.get("http://127.0.0.1:8000/me")
  expect(response.status()).toBe(401)
  const body = await response.text()
  expect(body).toContain("unauthenticated")
  expect(body).not.toContain("eyJ")
})

test("account entry and recovery pages resize without a theme control", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("ledgerguard-theme", "dark"))
  const user = { id: fakeUserId, aud: "authenticated", app_metadata: {}, user_metadata: {} }
  await mockSupabase(page, async (route, url) => {
    if (url.pathname.endsWith("/verify")) {
      return fulfillJson(route, 200, {
        access_token: "test.header.signature", refresh_token: "test-refresh",
        expires_in: 3600, token_type: "bearer", user,
      })
    }
    if (url.pathname.endsWith("/user")) return fulfillJson(route, 200, user)
    await fulfillJson(route, 401, { message: "invalid" })
  })
  for (const path of ["/login", "/signup", "/forgot-password", "/reset-password?token_hash=fixture&type=recovery"]) {
    await page.goto(path)
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible()
    await expect(page.getByRole("button", { name: /theme/i })).toHaveCount(0)
    await expect(page.locator(".lg-light:visible")).toHaveCSS("color-scheme", "light")
    for (const width of [1280, 1470, 900, 390, 320]) {
      await page.setViewportSize({ width, height: 835 })
      await expect(page.locator(".lg-light:visible")).toHaveCSS("width", width + "px")
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
    }
  }
  await expect(page.getByRole("button", { name: "Save password" })).toBeVisible()
  await page.locator("#new-password").fill("example-password-one")
  await page.locator("#confirm-password").fill("example-password-two")
  await page.getByRole("button", { name: "Save password" }).click()
  await expect(alert(page)).toContainText("Those passwords do not match.")
})


test("mock recovery preserves the PKCE verifier and reports a successful update", async ({ page }) => {
  const user = { id: fakeUserId, aud: "authenticated", app_metadata: {}, user_metadata: {} }
  let updated = false
  await mockSupabase(page, async (route, url) => {
    if (url.pathname.endsWith("/recover")) return fulfillJson(route, 200, {})
    if (url.pathname.endsWith("/token")) {
      expect(url.searchParams.get("grant_type")).toBe("pkce")
      return fulfillJson(route, 200, {
        access_token: "test.header.signature", refresh_token: "test-refresh",
        expires_in: 3600, token_type: "bearer", user,
      })
    }
    if (url.pathname.endsWith("/user")) {
      if (route.request().method() === "PUT") updated = true
      return fulfillJson(route, 200, user)
    }
    await fulfillJson(route, 401, { message: "invalid" })
  })
  await page.goto("/forgot-password")
  await textbox(page, "Email").fill("fixture@example.com")
  await page.getByRole("button", { name: "Send recovery email" }).click()
  await expect(page.getByText(/If this address is eligible/)).toBeVisible()
  await page.goto("/reset-password?code=fixture")
  await page.locator("#new-password").fill("test-only-password")
  await page.locator("#confirm-password").fill("test-only-password")
  await page.getByRole("button", { name: "Save password" }).click()
  await expect(page.getByRole("heading", { name: "Password updated" })).toBeVisible()
  expect(updated).toBe(true)
  expect(new URL(page.url()).search).toBe("")
})

test("recovery rate limit gives a wait time", async ({ page }) => {
  await mockSupabase(page, route => fulfillJson(route, 429, { msg: "Only request this after 30 seconds." }))
  await page.goto("/forgot-password")
  await textbox(page, "Email").fill("fixture@example.com")
  await page.getByRole("button", {name: "Send recovery email"}).click()
  await expect(alert(page)).toContainText("Wait 30 seconds")
})
