import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { TicketCard } from "../../components/tickets/TicketCard";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateTime, formatMoney } from "../../lib/format";
import type { BookingDetail, Payment, SimulatePaymentResponse } from "../../types/api";

export function BookingDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [booking, setBooking] = useState<BookingDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [processing, setProcessing] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );

  const loadBooking = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    try {
      const res = await apiRequest<BookingDetail>(`/bookings/${id}/`);
      setBooking(res);
    } catch (err) {
      setFeedback({ type: "error", text: extractFieldErrors(err) });
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadBooking();
  }, [loadBooking]);

  const handleSimulatedPayment = async (result: "success" | "failure") => {
    if (!booking) return;
    setProcessing(true);
    setFeedback(null);
    try {
      const initiated = await apiRequest<Payment>(`/bookings/${booking.id}/payments/`, {
        method: "POST",
      });
      const sim = await apiRequest<SimulatePaymentResponse>(
        `/payments/${initiated.id}/simulate/`,
        {
          method: "POST",
          body: { result },
        },
      );
      setBooking(sim.booking);
      setFeedback({
        type: result === "success" ? "success" : "error",
        text:
          result === "success"
            ? "Payment confirmed and electronic tickets generated."
            : "Payment failed. Reserved ticket inventory has been released.",
      });
    } catch (err) {
      setFeedback({ type: "error", text: extractFieldErrors(err) });
    } finally {
      setProcessing(false);
    }
  };

  if (loading) {
    return (
      <AppShell headerTitle="Booking Summary">
        <Spinner />
      </AppShell>
    );
  }

  if (!booking) {
    return (
      <AppShell headerTitle="Booking Summary">
        <Alert message={feedback?.text || "Booking not found."} />
        <Link to="/attendee/bookings">
          <Button variant="secondary">Back to bookings</Button>
        </Link>
      </AppShell>
    );
  }

  const badge = statusToBadge(booking.status);

  return (
    <AppShell headerTitle={`Booking ${booking.reference}`}>
      <div className="flex flex-wrap items-center justify-between gap-md">
        <div>
          <p className="font-mono text-mono-md text-on-surface-variant">{booking.reference}</p>
          <h1 className="font-headline text-headline-lg text-on-surface">{booking.event_title}</h1>
        </div>
        <Badge variant={badge.variant} icon={badge.icon}>
          {booking.status}
        </Badge>
      </div>

      {feedback ? (
        <Alert
          variant={feedback.type}
          message={feedback.text}
          onDismiss={() => setFeedback(null)}
        />
      ) : null}

      {/* Booking Items & Server Total */}
      <section className="bg-surface border border-outline rounded p-xl flex flex-col gap-md">
        <h2 className="font-title text-title-lg text-on-surface">Order Summary</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead className="bg-surface-variant border-b border-outline">
              <tr>
                <th className="px-lg py-md font-label text-label-md text-on-surface-variant">Ticket type</th>
                <th className="px-lg py-md font-label text-label-md text-on-surface-variant text-right">Qty</th>
                <th className="px-lg py-md font-label text-label-md text-on-surface-variant text-right">Unit price</th>
                <th className="px-lg py-md font-label text-label-md text-on-surface-variant text-right">Line total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline">
              {booking.items.map((item) => (
                <tr key={item.id}>
                  <td className="px-lg py-md font-body text-body-md text-on-surface">{item.ticket_type_name}</td>
                  <td className="px-lg py-md font-body text-body-md text-on-surface text-right tabular-nums">
                    {item.quantity}
                  </td>
                  <td className="px-lg py-md font-body text-body-md text-on-surface text-right tabular-nums">
                    {formatMoney(item.unit_price)}
                  </td>
                  <td className="px-lg py-md font-body text-body-md text-on-surface text-right tabular-nums">
                    {formatMoney(item.line_total)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="flex items-center justify-between pt-md border-t border-outline">
          <span className="font-title text-title-md text-on-surface">Server-Calculated Total</span>
          <span className="font-headline text-headline-lg text-primary tabular-nums">
            {formatMoney(booking.total_amount)}
          </span>
        </div>

        {booking.status === "PENDING" ? (
          <div className="p-lg bg-surface-variant border border-outline rounded flex flex-wrap items-center justify-between gap-md">
            <div>
              <p className="font-title text-title-md text-on-surface">Simulated Online Payment</p>
              <p className="font-body text-body-sm text-on-surface-variant">
                Complete payment to issue electronic QR tickets, or simulate failure to release inventory.
              </p>
            </div>
            <div className="flex items-center gap-sm">
              <Button
                variant="danger"
                disabled={processing}
                onClick={() => void handleSimulatedPayment("failure")}
              >
                Simulate Failure
              </Button>
              <Button
                variant="primary"
                disabled={processing}
                onClick={() => void handleSimulatedPayment("success")}
              >
                {processing ? "Processing..." : "Pay & Confirm"}
              </Button>
            </div>
          </div>
        ) : null}
      </section>

      {/* Payments History */}
      {booking.payments.length > 0 ? (
        <section className="bg-surface border border-outline rounded p-xl flex flex-col gap-md">
          <h2 className="font-title text-title-lg text-on-surface">Payment History</h2>
          <div className="divide-y divide-outline">
            {booking.payments.map((p) => {
              const pBadge = statusToBadge(p.status);
              return (
                <div key={p.id} className="py-md flex flex-wrap items-center justify-between gap-sm">
                  <div>
                    <p className="font-label text-label-md text-on-surface">{p.method}</p>
                    <p className="font-body text-body-sm text-on-surface-variant">
                      {formatDateTime(p.completed_at || p.created_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-md">
                    <span className="font-title text-title-md text-on-surface tabular-nums">
                      {formatMoney(p.amount)}
                    </span>
                    <Badge variant={pBadge.variant} icon={pBadge.icon}>
                      {p.status}
                    </Badge>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      ) : null}

      {/* Electronic Tickets */}
      {booking.tickets.length > 0 ? (
        <section className="flex flex-col gap-md">
          <h2 className="font-title text-title-lg text-on-surface">
            Electronic Tickets ({booking.tickets.length})
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-lg">
            {booking.tickets.map((ticket) => (
              <TicketCard key={ticket.id} ticket={ticket} />
            ))}
          </div>
        </section>
      ) : null}
    </AppShell>
  );
}
