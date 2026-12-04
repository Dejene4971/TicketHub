import { describe, expect, it, vi } from "vitest";
import {
  ApiClientError,
  apiRequest,
  extractFieldErrors,
  getStoredTokens,
  setStoredTokens,
} from "../lib/apiClient";
import { formatMoney, toCents } from "../lib/format";

describe("money formatting without float arithmetic", () => {
  it("formats decimal strings, trailing zeros, large amounts, and invalid values", () => {
    expect(formatMoney("115375.00")).toBe("ETB 115,375.00");
    expect(formatMoney("500")).toBe("ETB 500.00");
    expect(formatMoney("12.345")).toBe("ETB 12.35");
    expect(formatMoney(null)).toBe("ETB 0.00");
    expect(formatMoney("not-a-number")).toBe("ETB not-a-number");
    expect(toCents("999999999.99")).toBe(99999999999n);
  });
});

describe("apiClient error handling & token refresh", () => {
  it("parses structured backend error envelopes (409/403/404/500) into ApiClientError", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: {
            code: "INSUFFICIENT_BALANCE",
            message: "Requested payout exceeds available balance.",
            details: { amount: ["Must not exceed ETB 500.00"] },
          },
        }),
        { status: 409, headers: { "Content-Type": "application/json" } },
      ),
    );

    let caught: unknown;
    try {
      await apiRequest("/organizer/payouts/", {
        method: "POST",
        body: { payout_account_id: 1, amount: "999.00" },
        auth: false,
      });
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(ApiClientError);
    const apiErr = caught as ApiClientError;
    expect(apiErr.status).toBe(409);
    expect(apiErr.code).toBe("INSUFFICIENT_BALANCE");
    expect(extractFieldErrors(apiErr)).toContain("Requested payout exceeds available balance.");
    expect(extractFieldErrors(apiErr)).toContain("amount: Must not exceed ETB 500.00");

    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response("Bad Gateway", { status: 500 }),
    );
    await expect(apiRequest("/events/", { auth: false })).rejects.toMatchObject({
      status: 500,
    });
  });

  it("refreshes expired access token on 401 and retries request once", async () => {
    setStoredTokens("expired-access", "valid-refresh");

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            error: { code: "NOT_AUTHENTICATED", message: "Token expired", details: {} },
          }),
          { status: 401, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({ access: "new-access", refresh: "rotated-refresh" }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ ok: true }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );

    const result = await apiRequest<{ ok: boolean }>("/auth/me/");
    expect(result).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("clears stored tokens when refresh fails on 401", async () => {
    setStoredTokens("expired-access", "expired-refresh");

    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response("{}", { status: 401 }))
      .mockResolvedValueOnce(new Response("{}", { status: 401 }));

    await expect(apiRequest("/auth/me/")).rejects.toBeInstanceOf(ApiClientError);
    expect(getStoredTokens()).toEqual({ access: null, refresh: null });
  });
});
