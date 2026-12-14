// Drives the cron handler against a stubbed `fetch`, so each way a dispatch can end is
// checked without a token, a network call or a deployed Worker.
//
//     node --test infra/main-health-dispatch/test/dispatch.test.mjs
//
// The three failing paths are the ones a reader meets: no secret on the Worker, and a
// token GitHub refuses with 401 or 403. The fourth is the success, so a change that makes
// the handler throw on a 204 is caught here rather than by a quiet cron.

import assert from "node:assert/strict";
import test from "node:test";

import worker from "../src/index.js";

const AT = Date.UTC(2026, 11, 12, 4, 30, 42);
const TOKEN = "not-a-real-token";

/** Run one cron at `AT` with `env`, and restore `fetch` and `console.log` afterwards. */
async function scheduled(env, fetchImpl) {
  const realFetch = globalThis.fetch;
  const realLog = console.log;
  const lines = [];
  globalThis.fetch = fetchImpl;
  console.log = (line) => lines.push(line);
  try {
    await worker.scheduled({ scheduledTime: AT }, env);
    return lines;
  } finally {
    globalThis.fetch = realFetch;
    console.log = realLog;
  }
}

/** A `fetch` that answers every call with `status` and `body`, and counts the calls. */
function answers(status, body = "") {
  const calls = [];
  const impl = async (url, init) => {
    calls.push({ url, init });
    // A 204 may carry no body: the constructor refuses one, as GitHub sends none.
    return new Response(status === 204 ? null : body, { status });
  };
  impl.calls = calls;
  return impl;
}

test("a missing secret throws the message that names the fix, before any request", async () => {
  const fetchImpl = answers(204);
  await assert.rejects(scheduled({}, fetchImpl), {
    message:
      "GITHUB_DISPATCH_TOKEN is not set: add it with `npx wrangler secret put GITHUB_DISPATCH_TOKEN`",
  });
  assert.equal(fetchImpl.calls.length, 0);
});

test("a 401 names the expired token or the missing Actions permission", async () => {
  const fetchImpl = answers(401, '{"message":"Bad credentials"}');
  await assert.rejects(
    scheduled({ GITHUB_DISPATCH_TOKEN: TOKEN }, fetchImpl),
    (error) =>
      error.message ===
      "could not dispatch main-health-audit.yml on main: GitHub answered 401, " +
        'the token is expired or lacks Actions: write: {"message":"Bad credentials"}'
  );
  assert.equal(fetchImpl.calls.length, 1);
});

test("a 403 names the expired token or the missing Actions permission", async () => {
  const fetchImpl = answers(403, '{"message":"Resource not accessible by personal access token"}');
  await assert.rejects(
    scheduled({ GITHUB_DISPATCH_TOKEN: TOKEN }, fetchImpl),
    (error) =>
      error.message ===
      "could not dispatch main-health-audit.yml on main: GitHub answered 403, " +
        'the token is expired or lacks Actions: write: ' +
        '{"message":"Resource not accessible by personal access token"}'
  );
  assert.equal(fetchImpl.calls.length, 1);
});

test("a 204 logs the dispatch with the workflow, the ref and the time", async () => {
  const fetchImpl = answers(204);
  const lines = await scheduled({ GITHUB_DISPATCH_TOKEN: TOKEN }, fetchImpl);
  assert.deepEqual(lines, [
    "dispatched main-health-audit.yml on main at 2026-12-12T04:30:42.000Z",
  ]);
  assert.equal(fetchImpl.calls.length, 1);
  const { url, init } = fetchImpl.calls[0];
  assert.equal(
    url,
    "https://api.github.com/repos/hyrated117/Cloudflare-Network-Diagnostic-Tool/actions/workflows/main-health-audit.yml/dispatches"
  );
  assert.equal(init.headers.authorization, `Bearer ${TOKEN}`);
  assert.deepEqual(JSON.parse(init.body), { ref: "main" });
});
