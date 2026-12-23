import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ApiError } from "@/lib/api";
import { safeNext } from "@/features/auth/session";

afterEach(() => vi.unstubAllGlobals());

function stubFetch(response: Response | Error) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => (response instanceof Error ? Promise.reject(response) : Promise.resolve(response))),
  );
}

describe("api()", () => {
  it("maps the API error schema onto ApiError", async () => {
    stubFetch(
      new Response(
        JSON.stringify({
          error: { code: "invalid_credentials", message: "Incorrect email or password.", request_id: "r1" },
        }),
        { status: 401, headers: { "content-type": "application/json" } },
      ),
    );
    const err = await api("/auth/login", { method: "POST", json: {} }).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 401, code: "invalid_credentials", requestId: "r1" });
  });

  it("reports an unreachable API without leaking a raw proxy page", async () => {
    stubFetch(new Response("<html>Bad gateway</html>", { status: 502 }));
    const err = await api("/auth/me").catch((e: unknown) => e);
    expect(err).toMatchObject({ code: "service_unavailable", status: 502 });
  });

  it("reports network failures", async () => {
    stubFetch(new TypeError("Failed to fetch"));
    const err = await api("/auth/me").catch((e: unknown) => e);
    expect(err).toMatchObject({ code: "network_error", status: 0 });
  });

  it("returns undefined for 204", async () => {
    stubFetch(new Response(null, { status: 204 }));
    await expect(api("/auth/logout", { method: "POST" })).resolves.toBeUndefined();
  });
});

describe("safeNext", () => {
  it.each([
    [null, "/workspace"],
    ["/workspace/text", "/workspace/text"],
    ["https://evil.example", "/workspace"],
    ["//evil.example", "/workspace"],
    ["/\\evil.example", "/workspace"],
  ])("safeNext(%s) -> %s", (input, expected) => {
    expect(safeNext(input)).toBe(expected);
  });
});
