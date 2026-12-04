import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { TicketCard } from "../../components/tickets/TicketCard";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatCents, formatDateTime, formatMoney, toCents } from "../../lib/format";
import type { BookingDetail, PaginatedResponse, POSEvent } from "../../types/api";

export function POSSellPage() {
  const [events, setEvents] = useState<POSEvent[]>([]);
  const [selectedEventId, setSelectedEventId] = useState<number | null>(null);
  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState<BookingDetail | null>(null);

  const loadAssignedEvents = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<PaginatedResponse<POSEvent>>("/pos/events/");
      setEvents(res.results);
      setSelectedEventId((prev) => {
        if (prev && res.results.some((e) => e.id === prev)) return prev;
        return res.results[0]?.id ?? null;
      });
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAssignedEvents();
  }, [loadAssignedEvents]);

  const selectedEvent = events.find((e) => e.id === selectedEventId) ?? null;

  const updateQty = (ttId: number, delta: number, maxAllowed: number) => {
    setQuantities((prev) => {
      const current = prev[ttId] ?? 0;
      const next = Math.max(0, Math.min(maxAllowed, current + delta));
      return { ...prev, [ttId]: next };
    });
  };

  const selectedItems = (selectedEvent?.ticket_types ?? [])
    .map((tt) => ({ ticketType: tt, quantity: quantities[tt.id] ?? 0 }))
    .filter((row) => row.quantity > 0);

  const estimatedCents = selectedItems.reduce<bigint>((sum, row) => {
    const unitCents = toCents(row.ticketType.price) ?? 0n;
    return sum + unitCents * BigInt(row.quantity);
  }, 0n);

  const handleOpenConfirm = (e: FormEvent) => {
    e.preventDefault();
    if (!selectedEvent || selectedItems.length === 0) {
      setError("Select at least one ticket before recording a cash sale.");
      return;
    }
    setError("");
    setConfirmOpen(true);
  };

  const handleCompleteCashSale = async () => {
    if (!selectedEvent || selectedItems.length === 0) return;

    setSubmitting(true);
    setError("");
    setReceipt(null);
    try {
      const sale = await apiRequest<BookingDetail>("/pos/sales/", {
        method: "POST",
        body: {
          event_id: selectedEvent.id,
          items: selectedItems.map((row) => ({
            ticket_type_id: row.ticketType.id,
            quantity: row.quantity,
          })),
        },
      });
      setConfirmOpen(false);
      setReceipt(sale);
      setQuantities({});
      await loadAssignedEvents();
    } catch (err) {
      setConfirmOpen(false);
      setError(extractFieldErrors(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell headerTitle="Sell Tickets (POS)">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">
          Point of Sale — Cash Checkout
        </h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          Payment method is fixed to Cash. Issue instant confirmed tickets for assigned published events.
        </p>
      </div>

      {error ? <Alert message={error} onDismiss={() => setError("")} /> : null}

      {loading ? (
        <Spinner label="Loading assigned events..." />
      ) : events.length === 0 ? (
        <EmptyState
          icon="event_busy"
          title="No assigned events available"
          description="Ask your organizer to assign a published event to your POS account."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-lg items-start">
          <form
            onSubmit={handleOpenConfirm}
            className="lg:col-span-2 bg-surface border border-outline rounded p-lg flex flex-col gap-lg"
          >
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Select Assigned Event</span>
              <select
                aria-label="Select assigned event"
                value={selectedEventId ?? ""}
                onChange={(e) => {
                  setSelectedEventId(Number(e.target.value));
                  setQuantities({});
                  setReceipt(null);
                }}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
              >
                {events.map((ev) => (
                  <option key={ev.id} value={ev.id}>
                    {ev.title} — {ev.venue} ({formatDateTime(ev.starts_at)})
                  </option>
                ))}
              </select>
            </label>

            {selectedEvent ? (
              <div className="flex flex-col gap-md">
                <h2 className="font-title text-title-lg text-on-surface">Ticket Tiers</h2>
                {selectedEvent.ticket_types.length === 0 ? (
                  <p className="font-body text-body-md text-on-surface-variant">
                    No ticket types configured for this event.
                  </p>
                ) : (
                  selectedEvent.ticket_types.map((tt) => {
                    const qty = quantities[tt.id] ?? 0;
                    const maxAllowed = Math.min(tt.remaining, tt.max_per_purchase);
                    const ttBadge = statusToBadge(tt.sale_status);
                    return (
                      <div
                        key={tt.id}
                        className="border border-outline rounded p-md bg-background flex flex-col sm:flex-row sm:items-center justify-between gap-md"
                      >
                        <div>
                          <div className="flex items-center gap-sm">
                            <span className="font-title text-title-md text-on-surface">
                              {tt.name}
                            </span>
                            <Badge variant={ttBadge.variant} icon={ttBadge.icon}>
                              {tt.sale_status}
                            </Badge>
                          </div>
                          <p className="font-mono text-title-md font-semibold text-primary tabular-nums mt-xs">
                            {formatMoney(tt.price)}
                          </p>
                          <p className="font-body text-body-sm text-on-surface-variant tabular-nums">
                            {tt.remaining} remaining • max {tt.max_per_purchase}
                          </p>
                        </div>

                        <div className="flex items-center gap-sm">
                          <button
                            type="button"
                            aria-label={`Decrease ${tt.name} quantity`}
                            disabled={qty <= 0 || !tt.is_on_sale}
                            onClick={() => updateQty(tt.id, -1, maxAllowed)}
                            className="min-h-touch-target w-[44px] rounded border border-outline bg-surface text-title-lg disabled:opacity-40"
                          >
                            −
                          </button>
                          <span
                            data-testid={`pos-qty-${tt.id}`}
                            className="w-8 text-center font-mono text-title-md tabular-nums"
                          >
                            {qty}
                          </span>
                          <button
                            type="button"
                            aria-label={`Increase ${tt.name} quantity`}
                            disabled={qty >= maxAllowed || !tt.is_on_sale}
                            onClick={() => updateQty(tt.id, 1, maxAllowed)}
                            className="min-h-touch-target w-[44px] rounded border border-outline bg-surface text-title-lg disabled:opacity-40"
                          >
                            +
                          </button>
                        </div>
                      </div>
                    );
                  })
                )}

                <div className="border-t border-outline pt-md flex flex-col sm:flex-row sm:items-center justify-between gap-md">
                  <div>
                    <p className="font-label text-label-md text-on-surface-variant">
                      Estimated Cash Due (server confirms total)
                    </p>
                    <p className="font-mono text-headline-md font-semibold text-on-surface tabular-nums">
                      {formatCents(estimatedCents)}
                    </p>
                  </div>
                  <Button
                    type="submit"
                    loading={submitting}
                    disabled={selectedItems.length === 0}
                    icon="payments"
                  >
                    Record Cash Sale
                  </Button>
                </div>
              </div>
            ) : null}
          </form>

          <aside className="bg-surface border border-outline rounded p-lg flex flex-col gap-md">
            <div className="flex items-center justify-between gap-sm">
              <h2 className="font-title text-title-lg text-on-surface">Sale Receipt</h2>
              {receipt ? (
                <Button
                  variant="ghost"
                  icon="refresh"
                  onClick={() => setReceipt(null)}
                >
                  Sell Another
                </Button>
              ) : null}
            </div>
            {!receipt ? (
              <p className="font-body text-body-md text-on-surface-variant">
                Complete a cash sale to view the booking reference and printable QR tickets.
              </p>
            ) : (
              <div className="flex flex-col gap-md">
                <Alert
                  variant="success"
                  message={`Cash sale ${receipt.reference} confirmed (${formatMoney(
                    receipt.total_amount,
                  )}).`}
                />
                {receipt.tickets.map((t) => (
                  <TicketCard key={t.id} ticket={t} />
                ))}
              </div>
            )}
          </aside>
        </div>
      )}

      <ConfirmDialog
        open={confirmOpen}
        title="Confirm Cash Sale"
        description={`Collect ${formatCents(
          estimatedCents,
        )} (estimated) in cash for ${selectedEvent?.title ?? "this event"}? The server will calculate the final total and immediately issue valid QR tickets.`}
        confirmLabel="Confirm & Issue Tickets"
        loading={submitting}
        onCancel={() => setConfirmOpen(false)}
        onConfirm={() => void handleCompleteCashSale()}
      />
    </AppShell>
  );
}
