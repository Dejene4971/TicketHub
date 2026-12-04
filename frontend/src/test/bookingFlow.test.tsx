import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { setStoredTokens } from "../lib/apiClient";
import { AuthProvider } from "../contexts/AuthContext";
import { EventsListPage } from "../pages/public/EventsListPage";
import { EventDetailPage } from "../pages/public/EventDetailPage";
import { BookingDetailPage } from "../pages/attendee/BookingDetailPage";
import type {
  BookingDetail,
  EventDetail,
  EventSummary,
  PaginatedResponse,
  User,
} from "../types/api";

const ATTENDEE_USER: User = {
  id: 10,
  email: "attendee@example.com",
  full_name: "Abebe Bikila",
  phone: "+251911000010",
  role: "ATTENDEE",
  is_active: true,
  date_joined: "2026-12-01T00:00:00Z",
  organizer_status: null,
  organizer_profile: null,
};

const SAMPLE_EVENT: EventSummary = {
  id: 1,
  organizer_id: 2,
  organizer_name: "EthioEvents PLC",
  title: "Addis Tech Summit 2026",
  description: "Annual technology summit in Addis Ababa.",
  category: "CONFERENCE",
  venue: "Millennium Hall",
  starts_at: "2026-12-20T09:00:00Z",
  ends_at: "2026-12-20T18:00:00Z",
  image: null,
  status: "PUBLISHED",
  total_remaining: 50,
  min_price: "500.00",
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

const SAMPLE_EVENT_DETAIL: EventDetail = {
  ...SAMPLE_EVENT,
  ticket_types: [
    {
      id: 101,
      event: 1,
      name: "General Admission",
      price: "500.00",
      total_quantity: 50,
      sold_quantity: 0,
      remaining: 50,
      sale_start: "2026-12-01T00:00:00Z",
      sale_end: "2026-12-20T09:00:00Z",
      max_per_purchase: 5,
      is_on_sale: true,
      sale_status: "ON_SALE",
      created_at: "2026-12-01T00:00:00Z",
      updated_at: "2026-12-01T00:00:00Z",
    },
  ],
};

function makeJsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Event browsing, ticket selection, and simulated payment", () => {
  it("lists published events and navigates to ticket selection to create a booking", async () => {
    setStoredTokens("access-token", "refresh-token");
    const user = userEvent.setup();

    const createdBooking: BookingDetail = {
      id: 55,
      reference: "BK-2026-0055",
      event: 1,
      event_title: "Addis Tech Summit 2026",
      attendee: 10,
      pos_user: null,
      channel: "ONLINE",
      status: "PENDING",
      total_amount: "1000.00",
      items: [
        {
          id: 1,
          ticket_type: 101,
          ticket_type_name: "General Admission",
          quantity: 2,
          unit_price: "500.00",
          line_total: "1000.00",
        },
      ],
      created_at: "2026-12-04T10:00:00Z",
      confirmed_at: null,
      payments: [],
      tickets: [],
    };

    let capturedBookingPayload: Record<string, unknown> | null = null;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith("/auth/me/")) {
        return makeJsonResponse(ATTENDEE_USER);
      }
      if (url.includes("/events/1/ticket-types/")) {
        return makeJsonResponse(SAMPLE_EVENT_DETAIL.ticket_types);
      }
      if (url.includes("/events/1/")) {
        return makeJsonResponse(SAMPLE_EVENT_DETAIL);
      }
      if (url.includes("/events/")) {
        const page: PaginatedResponse<EventSummary> = {
          count: 1,
          next: null,
          previous: null,
          results: [SAMPLE_EVENT],
        };
        return makeJsonResponse(page);
      }
      if (url.endsWith("/bookings/")) {
        capturedBookingPayload = JSON.parse(String(init?.body ?? "{}")) as Record<
          string,
          unknown
        >;
        return makeJsonResponse(createdBooking, 201);
      }
      if (url.endsWith("/bookings/55/")) {
        return makeJsonResponse(createdBooking);
      }
      return makeJsonResponse({ error: { code: "NOT_FOUND", message: "Not found", details: {} } }, 404);
    });

    render(
      <MemoryRouter initialEntries={["/events"]}>
        <AuthProvider>
          <Routes>
            <Route path="/events" element={<EventsListPage />} />
            <Route path="/events/:id" element={<EventDetailPage />} />
            <Route path="/attendee/bookings/:id" element={<BookingDetailPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    const eventHeading = await screen.findByText("Addis Tech Summit 2026");
    expect(eventHeading).toBeInTheDocument();
    expect(screen.getByText("1 event found")).toBeInTheDocument();
    expect(screen.getByText("Available")).toBeInTheDocument();
    expect(screen.getByText("From ETB 500.00")).toBeInTheDocument();
    expect(screen.getByLabelText(/Sort events/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Reset$/i })).not.toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: /View tickets/i }));
    await screen.findByText("General Admission");

    const qtyInput = screen.getByLabelText(/Quantity for General Admission/i);
    await user.clear(qtyInput);
    await user.type(qtyInput, "2");

    await user.click(screen.getByRole("button", { name: /Reserve & Proceed to Payment/i }));

    await waitFor(() => {
      expect(screen.getAllByText(/BK-2026-0055/i).length).toBeGreaterThan(0);
    });
    expect(capturedBookingPayload).toEqual({
      event_id: 1,
      items: [{ ticket_type_id: 101, quantity: 2 }],
    });
    expect(capturedBookingPayload).not.toHaveProperty("total_amount");
    expect(capturedBookingPayload).not.toHaveProperty("price");
  });

  it("simulates online payment success and renders generated QR ticket", async () => {
    setStoredTokens("access-token", "refresh-token");
    const user = userEvent.setup();

    const pendingBooking: BookingDetail = {
      id: 77,
      reference: "BK-2026-0077",
      event: 1,
      event_title: "Addis Tech Summit 2026",
      attendee: 10,
      pos_user: null,
      channel: "ONLINE",
      status: "PENDING",
      total_amount: "500.00",
      items: [
        {
          id: 2,
          ticket_type: 101,
          ticket_type_name: "General Admission",
          quantity: 1,
          unit_price: "500.00",
          line_total: "500.00",
        },
      ],
      created_at: "2026-12-04T10:00:00Z",
      confirmed_at: null,
      payments: [],
      tickets: [],
    };

    const confirmedBooking: BookingDetail = {
      ...pendingBooking,
      status: "CONFIRMED",
      confirmed_at: "2026-12-04T10:02:00Z",
      tickets: [
        {
          id: 900,
          ticket_number: "TKT-2026-000900",
          qr_token: "qr-secret-900",
          status: "VALID",
          issued_at: "2026-12-04T10:02:00Z",
          event: 1,
          event_title: "Addis Tech Summit 2026",
          event_venue: "Millennium Hall",
          event_starts_at: "2026-12-20T09:00:00Z",
          event_ends_at: "2026-12-20T18:00:00Z",
          ticket_type_name: "General Admission",
          booking_reference: "BK-2026-0077",
        },
      ],
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      if (url.endsWith("/auth/me/")) return makeJsonResponse(ATTENDEE_USER);
      if (url.endsWith("/bookings/77/")) return makeJsonResponse(pendingBooking);
      if (url.endsWith("/bookings/77/payments/")) {
        return makeJsonResponse(
          {
            id: 301,
            booking: 77,
            method: "SIMULATED_ONLINE",
            amount: "500.00",
            status: "INITIATED",
            created_at: "2026-12-04T10:01:00Z",
            completed_at: null,
          },
          201,
        );
      }
      if (url.endsWith("/payments/301/simulate/")) {
        return makeJsonResponse({
          code: "PAYMENT_SUCCEEDED",
          already_processed: false,
          payment: {
            id: 301,
            booking: 77,
            method: "SIMULATED_ONLINE",
            amount: "500.00",
            status: "SUCCESS",
            created_at: "2026-12-04T10:01:00Z",
            completed_at: "2026-12-04T10:02:00Z",
          },
          booking: confirmedBooking,
        });
      }
      if (url.includes("/tickets/900/qr/")) {
        return new Response(new Blob(["png-bytes"], { type: "image/png" }), { status: 200 });
      }
      return makeJsonResponse({}, 404);
    });

    render(
      <MemoryRouter initialEntries={["/attendee/bookings/77"]}>
        <AuthProvider>
          <Routes>
            <Route path="/attendee/bookings/:id" element={<BookingDetailPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    const payBtn = await screen.findByRole("button", { name: /Pay & Confirm/i });
    await user.click(payBtn);

    expect(
      await screen.findByText(/Payment confirmed and electronic tickets generated/i),
    ).toBeInTheDocument();
    expect(screen.getByText("TKT-2026-000900")).toBeInTheDocument();
  });
});
