import assert from "node:assert/strict";
import test from "node:test";

// Provide minimal Vite import.meta.env shim when executing directly under Node test runner
globalThis.importMetaEnv = { VITE_API_BASE_URL: "http://localhost:8000/api/v1" };

import { normalizeApiError } from "../src/services/api.js";

test("normalizeApiError handles HTTP 400/401/403/404/409/422/429/500 cleanly", () => {
  const err400 = normalizeApiError({ response: { status: 400, data: { detail: "Bad filter" } } });
  assert.equal(err400.status, 400);
  assert.equal(err400.message, "Bad filter");

  const err401 = normalizeApiError({ response: { status: 401, data: {} } });
  assert.equal(err401.status, 401);
  assert.match(err401.message, /Authentication required/);

  const err403 = normalizeApiError({ response: { status: 403, data: {} } });
  assert.equal(err403.status, 403);
  assert.match(err403.message, /authorized/i);

  const err404 = normalizeApiError({ response: { status: 404, data: {} } });
  assert.equal(err404.status, 404);
  assert.match(err404.message, /not found/i);

  const err409 = normalizeApiError({ response: { status: 409, data: { detail: "Already approved" } } });
  assert.equal(err409.status, 409);
  assert.equal(err409.message, "Already approved");

  const err422 = normalizeApiError({
    response: {
      status: 422,
      data: { detail: [{ loc: ["body", "comments"], msg: "String should have at least 5 characters" }] },
    },
  });
  assert.equal(err422.status, 422);
  assert.match(err422.message, /comments: String should have at least 5 characters/);

  const err429 = normalizeApiError({ response: { status: 429, data: {} } });
  assert.equal(err429.status, 429);
  assert.match(err429.message, /Too many requests/);

  const err500 = normalizeApiError({
    response: { status: 500, data: { detail: "Traceback psycopg secret" } },
  });
  assert.equal(err500.status, 500);
  assert.doesNotMatch(err500.message, /Traceback|psycopg|secret/i);
});

test("normalizeApiError handles timeouts and network unavailable failures", () => {
  const timeoutErr = normalizeApiError({ code: "ECONNABORTED", message: "timeout of 25000ms exceeded" });
  assert.equal(timeoutErr.isTimeout, true);
  assert.equal(timeoutErr.isNetworkError, true);
  assert.match(timeoutErr.message, /timed out/i);

  const netErr = normalizeApiError({ message: "Network Error" });
  assert.equal(netErr.isNetworkError, true);
  assert.equal(netErr.status, 0);
  assert.match(netErr.message, /backend API/i);
});
