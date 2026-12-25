import { test } from "node:test"
import assert from "node:assert/strict"
import { getHealth, request, bindProfile } from "../src/services/api.ts"

const good = { status: "ok", database: "connected", local_only: true }

test("uses the Vite origin and recovers from a database failure", async t => {
  const mock = t.mock.method(globalThis, "fetch", async () => Response.json(good))
  mock.mock.mockImplementationOnce(async () =>
    Response.json({ error: { code: "database_error" } }, { status: 503 }))
  const signal = new AbortController().signal
  await assert.rejects(getHealth(signal), /database_error/)
  assert.deepEqual(await getHealth(signal), good)
  const [url, init] = mock.mock.calls[1].arguments
  assert.equal(url, "/api/v1/health")
  assert.equal(init.cache, "no-store")
})

test("HTTP 200 cannot hide a broken contract", async t => {
  const mock = t.mock.method(globalThis, "fetch")
  for (const value of [null, {}, { ...good, database: "down" }, { ...good, status: "error" },
                       { ...good, local_only: null }]) {
    mock.mock.mockImplementationOnce(async () => Response.json(value))
    await assert.rejects(getHealth(new AbortController().signal), /invalid_health_response/)
  }
  mock.mock.mockImplementationOnce(async () => new Response("<html></html>"))
  await assert.rejects(getHealth(new AbortController().signal), SyntaxError)
})

test("F1 previews and reads stay with the signed-in store", async t => {
  const mock=t.mock.method(globalThis,"fetch",async()=>Response.json({}))
  bindProfile("account")
  try {
    await request("/imports/suppliers",{method:"POST",body:new FormData()})
    await request("/products")
    for(const call of mock.mock.calls){
      const init=call.arguments[1]
      assert.equal(init.credentials,"same-origin")
      assert.equal(init.headers.get("X-StockGuard-Request"),"1")
      assert.equal(init.headers.get("X-StockGuard-Profile"),"account")
      assert.equal(init.headers.has("X-StockGuard-Workspace"),false)
    }
    assert.equal(mock.mock.calls[0].arguments[1].headers.has("content-type"),false)
  } finally {bindProfile("")}
})
