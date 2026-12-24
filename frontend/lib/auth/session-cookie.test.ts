import assert from "node:assert/strict"
import { createRequire } from "node:module"
import { test } from "node:test"

import { createServerClient } from "@supabase/ssr"
import { NextRequest } from "next/server.js"
import { stringToBase64URL } from "@supabase/ssr/dist/module/utils/base64url.js"
import { createChunks } from "@supabase/ssr/dist/module/utils/chunker.js"

const require = createRequire(import.meta.url)
const { RequestCookies } = require("next/dist/compiled/@edge-runtime/cookies/index.js")

const supabaseUrl = "https://example.supabase.co"
const supabaseKey = "sb_publishable_test"
const storageKey = "sb-example-auth-token"
const userId = "11111111-1111-4111-8111-111111111111"

function cookieHeader(accessToken: string, padding = "") {
  const session = {
    access_token: accessToken,
    refresh_token: "refresh-token",
    expires_at: Math.floor(Date.now() / 1000) + 3600,
    expires_in: 3600,
    token_type: "bearer",
    note: padding,
    user: {
      id: userId,
      aud: "authenticated",
      role: "authenticated",
      email: "person@example.com",
    },
  }
  const encoded = `base64-${stringToBase64URL(JSON.stringify(session))}`
  return createChunks(storageKey, encoded)
    .map((chunk) => `${chunk.name}=${encodeURIComponent(chunk.value)}`)
    .join("; ")
}

function installFetch(userStatus: number) {
  const calls: string[] = []
  const original = globalThis.fetch
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(typeof input === "string" ? input : input instanceof URL ? input.href : input.url)
    calls.push(url.pathname)
    if (url.pathname.endsWith("/user")) {
      const authorization = new Headers(init?.headers).get("authorization") ?? ""
      if (userStatus !== 200) {
        return new Response(JSON.stringify({ code: userStatus, error_code: "bad_jwt", msg: "invalid JWT" }), {
          status: userStatus,
          headers: { "content-type": "application/json" },
        })
      }
      assert.equal(authorization, "Bearer signed-token")
      return new Response(
        JSON.stringify({
          id: userId,
          aud: "authenticated",
          email: "person@example.com",
          app_metadata: {},
          user_metadata: {},
        }),
        { status: 200, headers: { "content-type": "application/json" } },
      )
    }
    return new Response(JSON.stringify({ message: "unexpected" }), { status: 404 })
  }) as typeof fetch
  return {
    calls,
    restore() {
      globalThis.fetch = original
    },
  }
}

async function readUser(cookie: string) {
  const headers = new Headers({ cookie })
  const cookies = new RequestCookies(headers)
  const supabase = createServerClient(supabaseUrl, supabaseKey, {
    cookies: {
      getAll() {
        return cookies.getAll()
      },
      setAll(cookiesToSet: { name: string; value: string }[]) {
        for (const { name, value } of cookiesToSet) {
          cookies.set(name, value)
        }
      },
    },
  })
  return supabase.auth.getUser()
}

test("the server reads a browser session cookie and keeps the access token intact", async () => {
  const fetchMock = installFetch(200)
  try {
    const { data, error } = await readUser(cookieHeader("signed-token"))
    assert.equal(error, null)
    assert.equal(data.user?.id, userId)
    assert.equal(fetchMock.calls.some((path) => path.endsWith("/user")), true)
  } finally {
    fetchMock.restore()
  }
})

test("the server reassembles a chunked session cookie before calling the auth server", async () => {
  const fetchMock = installFetch(200)
  try {
    const header = cookieHeader("signed-token", "x".repeat(8000))
    assert.equal(header.includes(`${storageKey}.0=`), true)
    const { data, error } = await readUser(header)
    assert.equal(error, null)
    assert.equal(data.user?.id, userId)
  } finally {
    fetchMock.restore()
  }
})

test("NextRequest keeps the chunked cookie value that the browser sent", async () => {
  const fetchMock = installFetch(200)
  try {
    const header = cookieHeader("signed-token", "x".repeat(8000))
    const direct = new RequestCookies(new Headers({ cookie: header })).getAll()
    const viaNext = new NextRequest("http://localhost:3000/account", { headers: { cookie: header } }).cookies.getAll()
    assert.equal(viaNext.length, direct.length)
    for (const cookie of direct) {
      const match = viaNext.find((item: { name: string; value: string }) => item.name === cookie.name)
      assert.equal(match?.value, cookie.value)
    }
    const { data, error } = await readUser(header)
    assert.equal(error, null)
    assert.equal(data.user?.id, userId)
  } finally {
    fetchMock.restore()
  }
})

test("a verified setSession writes a cookie the server can read back", async () => {
  const header = stringToBase64URL(JSON.stringify({ alg: "ES256", typ: "JWT" }))
  const payload = stringToBase64URL(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + 3600, sub: userId }))
  const accessToken = `${header}.${payload}.sig`
  const written: { name: string; value: string }[] = []
  const fetchMock = installFetch(200)
  const original = globalThis.fetch
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(typeof input === "string" ? input : input instanceof URL ? input.href : input.url)
    if (url.pathname.endsWith("/user")) {
      const authorization = new Headers(init?.headers).get("authorization") ?? ""
      assert.equal(authorization, `Bearer ${accessToken}`)
      return new Response(
        JSON.stringify({ id: userId, aud: "authenticated", email: "person@example.com" }),
        { status: 200, headers: { "content-type": "application/json" } },
      )
    }
    return original(input, init)
  }) as typeof fetch
  try {
    const headers = new Headers()
    const cookies = new RequestCookies(headers)
    const supabase = createServerClient(supabaseUrl, supabaseKey, {
      cookies: {
        getAll() {
          return cookies.getAll()
        },
        setAll(cookiesToSet: { name: string; value: string }[]) {
          written.push(...cookiesToSet.map(({ name, value }) => ({ name, value })))
          for (const { name, value } of cookiesToSet) {
            cookies.set(name, value)
          }
        },
      },
    })
    const { data, error } = await supabase.auth.setSession({
      access_token: accessToken,
      refresh_token: "refresh-token",
    })
    assert.equal(error, null)
    assert.equal(data.session?.user.id, userId)
    assert.equal(written.some((cookie) => cookie.name.includes("auth-token") && cookie.value.startsWith("base64-")), true)
    const { data: userData, error: userError } = await readUser(
      cookies.getAll().map((cookie: { name: string; value: string }) => `${cookie.name}=${encodeURIComponent(cookie.value)}`).join("; "),
    )
    assert.equal(userError, null)
    assert.equal(userData.user?.id, userId)
  } finally {
    fetchMock.restore()
  }
})

test("a rejected token is not treated as a signed-in user", async () => {
  const fetchMock = installFetch(403)
  try {
    const { data } = await readUser(cookieHeader("signed-token"))
    assert.equal(data.user, null)
  } finally {
    fetchMock.restore()
  }
})

test("expired session rotates cookies, persists and clears on logout with a simulated provider", async () => {
  const jar = new Map<string, string>()
  let rotations = 0
  const user = { id: userId, aud: "authenticated", user_metadata: {}, app_metadata: {} }
  function client() {
    return createServerClient(supabaseUrl, supabaseKey, {
      cookies: {
        getAll: () => Array.from(jar, ([name, value]) => ({ name, value })),
        setAll(values: { name: string; value: string }[]) {
          for (const { name, value } of values) {
            if (value) jar.set(name, value)
            else jar.delete(name)
          }
        },
      },
      global: {
        fetch: async input => {
          const url = new URL(String(input))
          if (url.pathname.endsWith("/token")) {
            rotations++
            return Response.json({ access_token: "test.new.session", refresh_token: "fixture-rotated", expires_in: 3600, token_type: "bearer", user })
          }
          if (url.pathname.endsWith("/user")) return Response.json(user)
          if (url.pathname.endsWith("/logout")) return new Response(null, { status: 204 })
          return new Response(null, { status: 401 })
        },
      },
    })
  }
  const expired = { access_token: "test.old.session", refresh_token: "fixture-old", expires_at: 1, user }
  jar.set(storageKey, "base64-" + stringToBase64URL(JSON.stringify(expired)))
  const first = client()
  assert.equal((await first.auth.getUser()).data.user?.id, userId)
  assert.equal(rotations, 1)
  const second = client()
  assert.equal((await second.auth.getUser()).data.user?.id, userId)
  assert.equal(rotations, 1)
  assert.equal((await second.auth.signOut()).error, null)
  assert.equal(jar.size, 0)
  assert.equal((await client().auth.getUser()).data.user, null)
})
