import assert from "node:assert/strict";
import { test } from "node:test";
import { LocalApi } from "../src/api.ts";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

test("mutations acquire and send the local session token header", async () => {
  const originalFetch = globalThis.fetch;
  const requests: { url: string; headers: Headers }[] = [];
  const methods: string[] = [];
  globalThis.fetch = async (input, init) => {
    const headers = new Headers(init?.headers);
    const url = String(input);
    requests.push({ url, headers });
    methods.push(init?.method ?? "GET");
    if (url.endsWith("/session")) return jsonResponse({ token: "session-1" });
    return jsonResponse({ accepted: true, operation_id: "operation-1" }, 202);
  };

  try {
    const api = new LocalApi();
    await api.refresh();
    await api.shutdown();
    const mutationRequests = requests.filter((request) => !request.url.endsWith("/session"));
    assert.equal(mutationRequests.length, 2);
    for (const request of mutationRequests) {
      assert.equal(request.headers.get("x-gow1-local-token"), "session-1");
    }
    assert.equal(methods[0], "POST", "session issuance must carry a browser Origin");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("a rejected stale token is renewed and the authorized request retried once", async () => {
  const originalFetch = globalThis.fetch;
  const tokens: string[] = [];
  let sessionCount = 0;
  globalThis.fetch = async (input, init) => {
    const url = String(input);
    if (url.endsWith("/session")) {
      sessionCount += 1;
      return jsonResponse({ token: sessionCount === 1 ? "old-token" : "new-token" });
    }
    const token = new Headers(init?.headers).get("x-gow1-local-token");
    tokens.push(token ?? "");
    if (token === "old-token") {
      return jsonResponse({ detail: "Token local no válido." }, 403);
    }
    return jsonResponse({ accepted: true, operation_id: "operation-2" }, 202);
  };

  try {
    const api = new LocalApi();
    await api.openSession();
    const result = await api.refresh();
    assert.deepEqual(tokens, ["old-token", "new-token"]);
    assert.equal(result.operation_id, "operation-2");
    assert.equal(sessionCount, 2);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("non-token authorization failures are not retried", async () => {
  const originalFetch = globalThis.fetch;
  let refreshCalls = 0;
  let sessionCount = 0;
  globalThis.fetch = async (input) => {
    const url = String(input);
    if (url.endsWith("/session")) {
      sessionCount += 1;
      return jsonResponse({ token: "session-1" });
    }
    refreshCalls += 1;
    return jsonResponse({ detail: "Origen local no permitido." }, 403);
  };

  try {
    const api = new LocalApi();
    await assert.rejects(api.refresh(), /Origen local no permitido/);
    assert.equal(refreshCalls, 1);
    assert.equal(sessionCount, 1);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
