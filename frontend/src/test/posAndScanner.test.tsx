import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../contexts/AuthContext";
import { setStoredTokens } from "../lib/apiClient";
import { POSSellPage } from "../pages/pos/POSSellPage";
import { ScannerValidatePage } from "../pages/scanner/ScannerValidatePage";
import type {
  BookingDetail,
  PaginatedResponse,
  POSEvent,
  ScannerEvent,
  User,
} from "../types/api";

const POS_USER: User = {
  id: 20,
  email: "pos@example.com",
  full_name: "Cashier One",
  phone: "",
  role: "POS",
  is_active: true,
  date_joined: "2026-12-01T00:00:00Z",
  organizer_status: null,
  organizer_profile: null,
};

const SCANNER_USER: User = {
  id: 30,
  email: "gate@example.com",
  full_name: "Gate Scanner",
  phone: "",
  role: "SCANNER",
  is_active: true,
  date_joined: "2026-12-01T00:00:00Z",
  organizer_status: null,
  organizer_profile: null,
};

function makeJsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("POS cash ticket sales & Scanner validation workflows", () => {
  it("records a POS cash sale for an assigned event and shows QR receipt", async () => {
    setStoredTokens("pos-access", "pos-refresh");
    const user = userEvent.setup();

    const posEvents: PaginatedResponse<POSEvent> = {
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 5,
          title: "Expo Night",
          category: "CONCERT",
          venue: "Skylight Hotel",
          starts_at: "2026-12-22T19:00:00Z",
          ends_at: "2026-12-22T23:00:00Z",
          status: "PUBLISHED",
          ticket_types: [
            {
              id: 501,
              event: 5,
              name: "VIP Pass",
              price: "1200.00",
              total_quantity: 20,
              sold_quantity: 1,
              remaining: 19,
              sale_start: "2026-12-01T00:00:00Z",
              sale_end: "2026-12-22T23:00:00Z",
              max_per_purchase: 5,
              is_on_sale: true,
              sale_status: "ON_SALE",
              created_at: "2026-12-01T00:00:00Z",
              updated_at: "2026-12-01T00:00:00Z",
            },
          ],
        },
      ],
    };

    const completedSale: BookingDetail = {
      id: 88,
      reference: "POS-2026-0088",
      event: 5,
      event_title: "Expo Night",
      attendee: null,
      pos_user: 20,
      channel: "POS",
      status: "CONFIRMED",
      total_amount: "1200.00",
      items: [
        {
          id: 1,
          ticket_type: 501,
          ticket_type_name: "VIP Pass",
          quantity: 1,
          unit_price: "1200.00",
          line_total: "1200.00",
        },
      ],
      created_at: "2026-12-04T11:00:00Z",
      confirmed_at: "2026-12-04T11:00:00Z",
      payments: [],
      tickets: [
        {
          id: 950,
          ticket_number: "TKT-POS-950",
          qr_token: "pos-qr-950",
          status: "VALID",
          issued_at: "2026-12-04T11:00:00Z",
          event: 5,
          event_title: "Expo Night",
          event_venue: "Skylight Hotel",
          event_starts_at: "2026-12-22T19:00:00Z",
          event_ends_at: "2026-12-22T23:00:00Z",
          ticket_type_name: "VIP Pass",
          booking_reference: "POS-2026-0088",
        },
      ],
    };

    let capturedPosPayload: Record<string, unknown> | null = null;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith("/auth/me/")) return makeJsonResponse(POS_USER);
      if (url.endsWith("/pos/events/")) return makeJsonResponse(posEvents);
      if (url.endsWith("/pos/sales/") && init?.method === "POST") {
        capturedPosPayload = JSON.parse(String(init.body ?? "{}")) as Record<string, unknown>;
        return makeJsonResponse(completedSale, 201);
      }
      if (url.includes("/tickets/950/qr/")) {
        return new Response(new Blob(["png-bytes"], { type: "image/png" }), { status: 200 });
      }
      return makeJsonResponse({}, 404);
    });

    render(
      <MemoryRouter initialEntries={["/pos/sell"]}>
        <AuthProvider>
          <Routes>
            <Route path="/pos/sell" element={<POSSellPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    await screen.findByText("VIP Pass");
    await user.click(screen.getByRole("button", { name: /Increase VIP Pass quantity/i }));
    await user.click(screen.getByRole("button", { name: /Record Cash Sale/i }));
    await user.click(await screen.findByRole("button", { name: /Confirm & Issue Tickets/i }));

    expect(
      await screen.findByText(/Cash sale POS-2026-0088 confirmed/i),
    ).toBeInTheDocument();
    expect(screen.getByText("TKT-POS-950")).toBeInTheDocument();
    expect(capturedPosPayload).toEqual({
      event_id: 5,
      items: [{ ticket_type_id: 501, quantity: 1 }],
    });
    expect(capturedPosPayload).not.toHaveProperty("total_amount");
  });

  it("displays VALID check-in confirmation and ALREADY_USED rejection details", async () => {
    setStoredTokens("scanner-access", "scanner-refresh");
    const user = userEvent.setup();

    const scannerEvents: PaginatedResponse<ScannerEvent> = {
      count: 1,
      next: null,
      previous: null,
      results: [
        {
          id: 5,
          title: "Expo Night",
          venue: "Skylight Hotel",
          starts_at: "2026-12-22T19:00:00Z",
          ends_at: "2026-12-22T23:00:00Z",
          status: "PUBLISHED",
          total_tickets_sold: 10,
          checked_in_count: 1,
        },
      ],
    };

    let scanCall = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith("/auth/me/")) return makeJsonResponse(SCANNER_USER);
      if (url.endsWith("/scanner/events/")) return makeJsonResponse(scannerEvents);
      if (url.endsWith("/tickets/validate/")) {
        scanCall += 1;
        if (scanCall === 1) {
          return makeJsonResponse({
            result: "VALID",
            message: "Ticket valid — attendee checked in.",
            ticket: {
              id: 950,
              ticket_number: "TKT-POS-950",
              status: "USED",
              ticket_type: "VIP Pass",
              event_id: 5,
              event_name: "Expo Night",
              event_venue: "Skylight Hotel",
              event_starts_at: "2026-12-22T19:00:00Z",
              event_ends_at: "2026-12-22T23:00:00Z",
            },
            check_in: {
              id: 12,
              checked_in_at: "2026-12-22T19:15:00Z",
              scanner_email: "gate@example.com",
              scanner_name: "Gate Scanner",
            },
          });
        }
        return makeJsonResponse(
          {
            result: "ALREADY_USED",
            message: "Ticket has already been checked in.",
            ticket: {
              id: 950,
              ticket_number: "TKT-POS-950",
              status: "USED",
              ticket_type: "VIP Pass",
              event_id: 5,
              event_name: "Expo Night",
              event_venue: "Skylight Hotel",
              event_starts_at: "2026-12-22T19:00:00Z",
              event_ends_at: "2026-12-22T23:00:00Z",
            },
            check_in: {
              id: 12,
              checked_in_at: "2026-12-22T19:15:00Z",
              scanner_email: "gate@example.com",
              scanner_name: "Gate Scanner",
            },
            error: {
              code: "ALREADY_USED",
              message: "Ticket has already been checked in.",
              details: {
                ticket: {
                  id: 950,
                  ticket_number: "TKT-POS-950",
                  status: "USED",
                  ticket_type: "VIP Pass",
                  event_id: 5,
                  event_name: "Expo Night",
                  event_venue: "Skylight Hotel",
                  event_starts_at: "2026-12-22T19:00:00Z",
                  event_ends_at: "2026-12-22T23:00:00Z",
                },
                check_in: {
                  id: 12,
                  checked_in_at: "2026-12-22T19:15:00Z",
                  scanner_email: "gate@example.com",
                  scanner_name: "Gate Scanner",
                },
              },
            },
          },
          409,
        );
      }
      return makeJsonResponse({}, 404);
    });

    render(
      <MemoryRouter initialEntries={["/scanner/validate"]}>
        <AuthProvider>
          <Routes>
            <Route path="/scanner/validate" element={<ScannerValidatePage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    const input = await screen.findByPlaceholderText(/Paste QR token or enter TKT/i);
    await user.type(input, "TKT-POS-950");
    await user.click(screen.getByRole("button", { name: /Validate & Check In/i }));

    await screen.findByText(/Ticket valid — attendee checked in/i);

    await user.type(input, "TKT-POS-950");
    await user.click(screen.getByRole("button", { name: /Validate & Check In/i }));

    await waitFor(() => {
      expect(screen.getByText(/Ticket has already been checked in/i)).toBeInTheDocument();
    });
    expect(screen.getAllByText(/ALREADY_USED/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/gate@example.com/i)).toBeInTheDocument();
  });

  it("renders a separate network error alert without faking a scan validation result", async () => {
    setStoredTokens("scanner-access", "scanner-refresh");
    const user = userEvent.setup();

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith("/auth/me/")) return makeJsonResponse(SCANNER_USER);
      if (url.endsWith("/scanner/events/")) {
        return makeJsonResponse({ count: 0, next: null, previous: null, results: [] });
      }
      if (url.endsWith("/tickets/validate/")) {
        throw new TypeError("Failed to fetch");
      }
      return makeJsonResponse({}, 404);
    });

    render(
      <MemoryRouter initialEntries={["/scanner/validate"]}>
        <AuthProvider>
          <Routes>
            <Route path="/scanner/validate" element={<ScannerValidatePage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    const input = await screen.findByPlaceholderText(/Paste QR token or enter TKT/i);
    await user.type(input, "TKT-OFFLINE-1");
    await user.click(screen.getByRole("button", { name: /Validate & Check In/i }));

    expect(
      await screen.findByText(/Request could not be verified: Failed to fetch/i),
    ).toBeInTheDocument();
  });
});
