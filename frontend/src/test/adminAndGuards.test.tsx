import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../contexts/AuthContext";
import { setStoredTokens } from "../lib/apiClient";
import { AdminPayoutsPage } from "../pages/admin/AdminPayoutsPage";
import type { PaginatedResponse, PayoutRequest, User } from "../types/api";

const ADMIN_USER: User = {
  id: 1,
  email: "admin@tickethub.test",
  full_name: "Admin User",
  phone: "",
  role: "ADMIN",
  is_active: true,
  date_joined: "2026-12-01T00:00:00Z",
  organizer_status: null,
  organizer_profile: null,
};

const ATTENDEE_USER: User = {
  ...ADMIN_USER,
  id: 2,
  email: "attendee@tickethub.test",
  full_name: "Attendee User",
  role: "ATTENDEE",
};

function makeJsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Route guards, 403/404 status views, and Admin payout review", () => {
  it("renders 403 Forbidden when non-admin visits /admin/payouts and 404 on unknown route", async () => {
    setStoredTokens("att-access", "att-refresh");

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith("/auth/me/")) return makeJsonResponse(ATTENDEE_USER);
      return makeJsonResponse({}, 404);
    });

    const { unmount } = render(
      <MemoryRouter initialEntries={["/admin/payouts"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/403 — Access Forbidden/i)).toBeInTheDocument();
    unmount();

    render(
      <MemoryRouter initialEntries={["/non-existent-route"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/404 — Page Not Found/i)).toBeInTheDocument();
  });

  it("handles Admin payout approval and surfaces 409 ALREADY_PROCESSED errors", async () => {
    setStoredTokens("admin-access", "admin-refresh");
    const user = userEvent.setup();

    let payoutRow: PayoutRequest = {
      id: 12,
      organizer: 4,
      organizer_name: "Addis Live Events",
      payout_account: 3,
      payout_account_summary: {
        id: 3,
        account_type: "BANK",
        bank_name: "CBE",
        account_name: "Addis Live Events",
        masked_account_number: "****4321",
        is_active: true,
        created_at: "2026-12-01T00:00:00Z",
        updated_at: "2026-12-01T00:00:00Z",
      },
      amount: "2500.00",
      status: "PENDING",
      admin_notes: "",
      requested_at: "2026-12-04T08:00:00Z",
      reviewed_by_email: null,
      reviewed_at: null,
    };

    let calls = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith("/auth/me/")) return makeJsonResponse(ADMIN_USER);
      if (url.includes("/admin/payouts/12/approve/") && init?.method === "POST") {
        calls += 1;
        if (calls === 1) {
          return makeJsonResponse(
            {
              error: {
                code: "ALREADY_PROCESSED",
                message: "This payout request was already reviewed.",
                details: {},
              },
            },
            409,
          );
        }
        payoutRow = { ...payoutRow, status: "APPROVED", admin_notes: "Paid via CBE" };
        return makeJsonResponse(payoutRow);
      }
      if (url.includes("/admin/payouts/")) {
        const page: PaginatedResponse<PayoutRequest> = {
          count: 1,
          next: null,
          previous: null,
          results: [payoutRow],
        };
        return makeJsonResponse(page);
      }
      return makeJsonResponse({}, 404);
    });

    render(
      <MemoryRouter initialEntries={["/admin/payouts"]}>
        <AuthProvider>
          <Routes>
            <Route path="/admin/payouts" element={<AdminPayoutsPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Addis Live Events")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^Approve$/i }));
    await user.click(await screen.findByRole("button", { name: /Confirm Approve/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/This payout request was already reviewed/i),
      ).toBeInTheDocument();
    });
  });
});
