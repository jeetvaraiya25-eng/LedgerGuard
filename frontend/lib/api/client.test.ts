import assert from "node:assert/strict"
import { afterEach, test } from "node:test"

import { ApiError, apiRequest, getHealth, getReadiness, resolveApiBaseUrl } from "./client.ts"

const originalFetch = globalThis.fetch
const FAKE_TOKEN = "fake-access-token"
const FAKE_PASSWORD = "fake-password-value"

afterEach(() => {
  globalThis.fetch = originalFetch
  delete process.env.NEXT_PUBLIC_API_BASE_URL
})

test("resolveApiBaseUrl uses the local default and strips a trailing slash", () => {
  assert.equal(resolveApiBaseUrl(undefined), "http://localhost:8000")
  assert.equal(resolveApiBaseUrl("http://127.0.0.1:8000/"), "http://127.0.0.1:8000")
})

test("resolveApiBaseUrl rejects credentialed URLs without echoing the secret", () => {
  assert.throws(
    () => resolveApiBaseUrl(`http://ledger:${FAKE_PASSWORD}@db.internal:8000`),
    (error: unknown) => {
      assert.ok(error instanceof ApiError)
      assert.equal(error.code, "invalid_base_url")
      assert.equal(error.message.includes(FAKE_PASSWORD), false)
      return true
    },
  )
})

test("getHealth returns the recognized fields and can attach a caller-supplied token", async () => {
  let calls = 0
  let authorization = ""
  globalThis.fetch = (async (_input: RequestInfo | URL, init?: RequestInit) => {
    calls += 1
    authorization = new Headers(init?.headers).get("authorization") ?? ""
    return new Response(JSON.stringify({ status: "ok", service: "ledgerguard-api", version: "0.1.0", secret: FAKE_TOKEN }), {
      status: 200,
      headers: { "content-type": "application/json" },
    })
  }) as typeof fetch

  const health = await getHealth({ accessToken: FAKE_TOKEN })
  assert.deepEqual(health, { status: "ok", service: "ledgerguard-api", version: "0.1.0" })
  assert.equal(calls, 1)
  assert.equal(authorization, `Bearer ${FAKE_TOKEN}`)
  assert.equal(JSON.stringify(health).includes(FAKE_TOKEN), false)
})

test("getReadiness accepts an unavailable database without throwing", async () => {
  globalThis.fetch = (async () =>
    new Response(JSON.stringify({ status: "unavailable", database: "disconnected" }), {
      status: 503,
      headers: { "content-type": "application/json" },
    })) as typeof fetch
  const readiness = await getReadiness()
  assert.deepEqual(readiness, { status: "unavailable", database: "disconnected" })
})

test("a failed connection becomes a safe error and is not retried", async () => {
  let calls = 0
  globalThis.fetch = (async () => {
    calls += 1
    throw new Error(`connect failed ${FAKE_PASSWORD}`)
  }) as typeof fetch
  await assert.rejects(getHealth(), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    assert.equal(error.code, "unavailable")
    assert.equal(error.message.includes(FAKE_PASSWORD), false)
    return true
  })
  assert.equal(calls, 1)
})

test("a GET retries a cold-start timeout and then succeeds", async () => {
  let calls = 0
  globalThis.fetch = (async () => {
    calls += 1
    if (calls < 3) {
      throw new Error("connect failed")
    }
    return new Response(JSON.stringify({ status: "QUEUED" }), {
      status: 200,
      headers: { "content-type": "application/json" },
    })
  }) as typeof fetch
  const payload = await apiRequest("/runs/example")
  assert.deepEqual(payload, { status: "QUEUED" })
  assert.equal(calls, 3)
})

test("a GET retries Render's cold-start 502 and then succeeds", async () => {
  let calls = 0
  globalThis.fetch = (async () => {
    calls += 1
    if (calls < 3) {
      return new Response("<html>502</html>", { status: 502, headers: { "content-type": "text/html" } })
    }
    return new Response(JSON.stringify({ status: "ok" }), { status: 200, headers: { "content-type": "application/json" } })
  }) as typeof fetch
  assert.deepEqual(await apiRequest("/workspaces"), { status: "ok" })
  assert.equal(calls, 3)
})

test("a GET is not retried after a 404", async () => {
  let calls = 0
  globalThis.fetch = (async () => {
    calls += 1
    return new Response(JSON.stringify({ code: "not_found", message: "Not found." }), { status: 404, headers: { "content-type": "application/json" } })
  }) as typeof fetch
  await assert.rejects(apiRequest("/runs/missing"), (error: unknown) => error instanceof ApiError && error.status === 404)
  assert.equal(calls, 1)
})

test("a POST is not retried after a 502", async () => {
  let calls = 0
  globalThis.fetch = (async () => {
    calls += 1
    return new Response("<html>502</html>", { status: 502 })
  }) as typeof fetch
  await assert.rejects(apiRequest("/workspaces", { method: "POST", body: { name: "x" } }), (error: unknown) => error instanceof ApiError && error.code === "unavailable")
  assert.equal(calls, 1)
})

test("a POST is not retried after a cold-start failure", async () => {
  let calls = 0
  globalThis.fetch = (async () => {
    calls += 1
    throw new Error("connect failed")
  }) as typeof fetch
  await assert.rejects(apiRequest("/datasets/example/runs", { method: "POST", body: { model_call_limit: 0 } }), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    assert.equal(error.code, "unavailable")
    return true
  })
  assert.equal(calls, 1)
})

test("an aborted request is reported as a timeout", async () => {
  globalThis.fetch = ((_input: RequestInfo | URL, init?: RequestInit) =>
    new Promise((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => {
        const error = new Error("aborted")
        error.name = "AbortError"
        reject(error)
      })
    })) as typeof fetch
  await assert.rejects(getHealth({ timeoutMs: 20 }), (error: unknown) => {
    assert.ok(error instanceof ApiError)
    assert.equal(error.code, "timeout")
    return true
  })
})
