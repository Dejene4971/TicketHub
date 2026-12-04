import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../contexts/AuthContext";
import { setStoredTokens } from "../lib/apiClient";
import { OrganizerPayoutsPage } from "../pages/organizer/OrganizerPayoutsPage";
import type {
  BalanceSummary,
  FinancialTransaction,
  PaginatedResponse,
  PayoutAccount,
  PayoutRequest,
  User,
} from "../types/api";

const ORGANIZER_USER: User = {
  id: 40,
  email: "org@example.com",
  full_name: "Marta Tadesse",
  phone: "+251911000040",
  role: "ORGANIZER",
  is_active: true,
  date_joined: "2026-12-01T00:00:00Z",
  organizer_status: "APPROVED",
  organizer_profile: {
    id: 4,
    organization_name: "EthioEvents PLC",
    phone: "+251911000040",
    description: "Live events organizer",
    status: "APPROVED",
    reviewed_at: "2026-12-01T12:00:00Z",
    rejection_note: "",
    created_at: "2026-12-01T00:00:00Z",
  },
};

function makeJsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Organizer payout submission and balance validation", () => {
  it("blocks over-balance payout inline and submits valid payout request", async () => {
    setStoredTokens("org-access", "org-refresh");
    const user = userEvent.setup();

    let balance: BalanceSummary = {
      gross_revenue: "10000.00",
      platform_fees: "500.00",
      net_income: "9500.00",
      approved_payouts: "2000.00",
      pending_payouts: "0.00",
      available_balance: "7500.00",
    };

    const accounts: PaginatedResponse<PayoutAccount> = {
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 9,
          account_type: "BANK",
          bank_name: "Commercial Bank of Ethiopia",
          account_name: "EthioEvents PLC",
          masked_account_number: "****6789",
          is_active: true,
          created_at: "2026-12-01T00:00:00Z",
          updated_at: "2026-12-01T00:00:00Z",
        },
      ],
    };

    const payoutsList: PayoutRequest[] = [];
    const emptyTx: PaginatedResponse<FinancialTransaction> = {
      count: 0,
      next: null,
      previous: null,
      results: [],
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith("/auth/me/")) return makeJsonResponse(ORGANIZER_USER);
      if (url.endsWith("/organizer/balance/")) return makeJsonResponse(balance);
      if (url.endsWith("/organizer/payout-accounts/")) return makeJsonResponse(accounts);
      if (url.includes("/organizer/transactions/")) return makeJsonResponse(emptyTx);
      if (url.includes("/organizer/payouts/") && init?.method === "POST") {
        const created: PayoutRequest = {
          id: 501,
          organizer: 4,
          organizer_name: "EthioEvents PLC",
          payout_account: 9,
          payout_account_summary: accounts.results[0],
          amount: "3000.00",
          status: "PENDING",
          admin_notes: "",
          requested_at: "2026-12-04T12:00:00Z",
          reviewed_by_email: null,
          reviewed_at: null,
        };
        payoutsList.unshift(created);
        balance = {
          ...balance,
          pending_payouts: "3000.00",
          available_balance: "4500.00",
        };
        return makeJsonResponse(created, 201);
      }
      if (url.includes("/organizer/payouts/")) {
        return makeJsonResponse({
          count: payoutsList.length,
          next: null,
          previous: null,
          results: payoutsList,
        });
      }
      return makeJsonResponse({}, 404);
    });

    render(
      <MemoryRouter initialEntries={["/organizer/payouts"]}>
        <AuthProvider>
          <Routes>
            <Route path="/organizer/payouts" element={<OrganizerPayoutsPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/ETB\s*7,500\.00/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Request Payout/i }));
    const amountInput = await screen.findByLabelText(/Amount \(ETB\)/i);

    await user.type(amountInput, "9000");
    await user.click(screen.getByRole("button", { name: /Submit Request/i }));

    expect(
      await screen.findByText(/Amount exceeds your available balance/i),
    ).toBeInTheDocument();

    await user.clear(amountInput);
    await user.type(amountInput, "3000");
    await user.click(screen.getByRole("button", { name: /Submit Request/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Payout request submitted for admin review/i),
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/ETB\s*4,500\.00/)).toBeInTheDocument();
  });
});
