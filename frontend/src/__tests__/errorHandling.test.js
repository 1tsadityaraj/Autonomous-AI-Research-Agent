import { describe, expect, it } from "vitest";
import { normalizeApiError } from "@/services/api";

describe("normalizeApiError centralized error handling", () => {
  it("handles HTTP 400/401/403/404/409/422/429/500 cleanly without leaking traces", () => {
    const err400 = normalizeApiError({ response: { status: 400, data: { detail: "Bad filter" } } });
    expect(err400.status).toBe(400);
    expect(err400.message).toBe("Bad filter");

    const err401 = normalizeApiError({ response: { status: 401, data: {} } });
    expect(err401.status).toBe(401);
    expect(err401.message).toMatch(/Authentication required/);

    const err403 = normalizeApiError({ response: { status: 403, data: {} } });
    expect(err403.status).toBe(403);
    expect(err403.message).toMatch(/authorized/i);

    const err404 = normalizeApiError({ response: { status: 404, data: {} } });
    expect(err404.status).toBe(404);
    expect(err404.message).toMatch(/not found/i);

    const err409 = normalizeApiError({
      response: { status: 409, data: { detail: "Already approved" } },
    });
    expect(err409.status).toBe(409);
    expect(err409.message).toBe("Already approved");

    const err422 = normalizeApiError({
      response: {
        status: 422,
        data: {
          detail: [{ loc: ["body", "comments"], msg: "String should have at least 5 characters" }],
        },
      },
    });
    expect(err422.status).toBe(422);
    expect(err422.message).toMatch(/comments: String should have at least 5 characters/);

    const err429 = normalizeApiError({ response: { status: 429, data: {} } });
    expect(err429.status).toBe(429);
    expect(err429.message).toMatch(/Too many requests/);

    const err500 = normalizeApiError({
      response: { status: 500, data: { detail: "Traceback psycopg secret" } },
    });
    expect(err500.status).toBe(500);
    expect(err500.message).not.toMatch(/Traceback|psycopg|secret/i);
  });

  it("handles timeouts and network unavailable failures", () => {
    const timeoutErr = normalizeApiError({
      code: "ECONNABORTED",
      message: "timeout of 25000ms exceeded",
    });
    expect(timeoutErr.isTimeout).toBe(true);
    expect(timeoutErr.isNetworkError).toBe(true);
    expect(timeoutErr.message).toMatch(/timed out/i);

    const netErr = normalizeApiError({ message: "Network Error" });
    expect(netErr.isNetworkError).toBe(true);
    expect(netErr.status).toBe(0);
    expect(netErr.message).toMatch(/backend API/i);
  });
});
