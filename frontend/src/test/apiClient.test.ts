import { describe, expect, it, vi } from "vitest";
import {
  ApiClientError,
  apiRequest,
  extractFieldErrors,
  setStoredTokens,
} from "../lib/apiClient";

describe("apiClient error handling & token refresh", () => {
  it("parses structured backend error envelopes into ApiClientError", async () => {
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
});
