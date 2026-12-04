import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { PublicLayout } from "../../components/layout/PublicNavbar";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Spinner } from "../../components/ui/Spinner";
import { useAuth } from "../../contexts/AuthContext";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatCents, formatDateTime, formatMoney, resolveMediaUrl, toCents } from "../../lib/format";
import type { BookingDetail, EventDetail, TicketType } from "../../types/api";

export function EventDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [event, setEvent] = useState<EventDetail | null>(null);
  const [ticketTypes, setTicketTypes] = useState<TicketType[]>([]);
  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    setLoading(true);
    setError(null);
    void (async () => {
      try {
        const [ev, tts] = await Promise.all([
          apiRequest<EventDetail>(`/events/${id}/`, { auth: Boolean(user) }),
          apiRequest<TicketType[]>(`/events/${id}/ticket-types/`, {
            auth: Boolean(user),
          }),
        ]);
        if (active) {
          setEvent(ev);
          setTicketTypes(tts);
        }
      } catch (err) {
        if (active) setError(extractFieldErrors(err));
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [id, user]);

  const setQty = (ttId: number, qty: number) => {
    setQuantities((prev) => ({
      ...prev,
      [ttId]: Math.max(0, qty),
    }));
  };

  const selectedItems = ticketTypes
    .filter((tt) => (quantities[tt.id] ?? 0) > 0)
    .map((tt) => ({ ticket_type_id: tt.id, quantity: quantities[tt.id] ?? 0 }));

  const estimatedCents = ticketTypes.reduce<bigint>((sum, tt) => {
    const q = BigInt(quantities[tt.id] ?? 0);
    const unitCents = toCents(tt.price) ?? 0n;
    return sum + unitCents * q;
  }, 0n);

  const handleBookNow = async () => {
    if (!event) return;
    if (!user) {
      navigate("/login");
      return;
    }
    if (selectedItems.length === 0) {
      setError("Select at least one ticket quantity.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const booking = await apiRequest<BookingDetail>("/bookings/", {
        method: "POST",
        body: { event_id: event.id, items: selectedItems },
      });
      navigate(`/attendee/bookings/${booking.id}`);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <PublicLayout>
        <Spinner label="Loading event details..." />
      </PublicLayout>
    );
  }

  if (!event) {
    return (
      <PublicLayout>
        <Alert message={error || "Event not found."} />
        <Link to="/events">
          <Button variant="secondary">Back to events</Button>
        </Link>
      </PublicLayout>
    );
  }

  const imageUrl = resolveMediaUrl(event.image);
  const eventBadge = statusToBadge(event.status);

  return (
    <PublicLayout>
      <div className="flex items-center gap-sm">
        <Link to="/events" className="text-primary font-label text-label-md hover:underline">
          Events
        </Link>
        <span className="text-on-surface-variant">/</span>
        <span className="font-label text-label-md text-on-surface truncate">{event.title}</span>
      </div>

      {error ? <Alert message={error} onDismiss={() => setError(null)} /> : null}

      <section className="bg-surface border border-outline rounded overflow-hidden">
        {imageUrl ? (
          <img
            src={imageUrl}
            alt={event.title}
            className="w-full h-[260px] object-cover border-b border-outline"
          />
        ) : null}
        <div className="p-xl flex flex-col gap-md">
          <div className="flex flex-wrap items-center justify-between gap-sm">
            <div className="flex items-center gap-sm">
              <Badge variant="primary">{event.category}</Badge>
              <Badge variant={eventBadge.variant} icon={eventBadge.icon}>
                {event.status}
              </Badge>
            </div>
            <span className="font-label text-label-md text-on-surface-variant">
              Organized by {event.organizer_name}
            </span>
          </div>
          <h1 className="font-headline text-headline-lg text-on-surface">{event.title}</h1>
          <p className="font-body text-body-lg text-on-surface-variant">{event.description}</p>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-md pt-sm border-t border-outline text-body-md">
            <div>
              <span className="font-label text-label-sm text-on-surface-variant block">Venue</span>
              <span className="text-on-surface">{event.venue}</span>
            </div>
            <div>
              <span className="font-label text-label-sm text-on-surface-variant block">Starts</span>
              <span className="text-on-surface">{formatDateTime(event.starts_at)}</span>
            </div>
            <div>
              <span className="font-label text-label-sm text-on-surface-variant block">Ends</span>
              <span className="text-on-surface">{formatDateTime(event.ends_at)}</span>
            </div>
          </div>
        </div>
      </section>

      <section className="bg-surface border border-outline rounded p-xl flex flex-col gap-md">
        <div className="flex flex-wrap items-center justify-between gap-sm">
          <h2 className="font-title text-title-lg text-on-surface">Select Tickets</h2>
          <span className="font-body text-body-sm text-on-surface-variant">
            Final total is calculated and confirmed by the server
          </span>
        </div>

        {ticketTypes.length === 0 ? (
          <p className="font-body text-body-md text-on-surface-variant">
            No ticket types configured for this event.
          </p>
        ) : (
          <div className="divide-y divide-outline border border-outline rounded">
            {ticketTypes.map((tt) => {
              const saleBadge = statusToBadge(tt.sale_status);
              const maxAllowed = Math.min(tt.remaining, tt.max_per_purchase);
              const qty = quantities[tt.id] ?? 0;

              return (
                <div
                  key={tt.id}
                  className="p-lg flex flex-wrap items-center justify-between gap-md"
                >
                  <div className="flex flex-col gap-xs">
                    <div className="flex items-center gap-sm">
                      <h3 className="font-title text-title-md text-on-surface">{tt.name}</h3>
                      <Badge variant={saleBadge.variant} icon={saleBadge.icon}>
                        {tt.sale_status}
                      </Badge>
                    </div>
                    <p className="font-body text-body-sm text-on-surface-variant tabular-nums">
                      {tt.remaining} of {tt.total_quantity} remaining · Max {tt.max_per_purchase} per order
                    </p>
                  </div>

                  <div className="flex items-center gap-lg">
                    <span className="font-headline text-title-lg text-on-surface tabular-nums">
                      {formatMoney(tt.price)}
                    </span>
                    <div className="flex items-center gap-xs">
                      <label htmlFor={`qty-${tt.id}`} className="sr-only">
                        Quantity for {tt.name}
                      </label>
                      <input
                        id={`qty-${tt.id}`}
                        type="number"
                        min={0}
                        max={maxAllowed}
                        disabled={!tt.is_on_sale}
                        value={qty}
                        onChange={(e) => setQty(tt.id, Number(e.target.value))}
                        className="w-[84px] min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface text-center tabular-nums disabled:bg-surface-variant"
                      />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-md pt-sm">
          <div>
            <p className="font-label text-label-sm text-on-surface-variant">Estimated selection</p>
            <p className="font-headline text-headline-lg text-on-surface tabular-nums">
              {formatCents(estimatedCents)}
            </p>
          </div>
          {user && user.role !== "ATTENDEE" ? (
            <Alert
              variant="info"
              message={`Signed in as ${user.role}. Online checkout is available for ATTENDEE accounts.`}
            />
          ) : (
            <Button
              variant="primary"
              disabled={submitting || selectedItems.length === 0}
              onClick={() => void handleBookNow()}
            >
              {submitting
                ? "Reserving tickets..."
                : user
                  ? "Reserve & Proceed to Payment"
                  : "Sign in to Book"}
            </Button>
          )}
        </div>
      </section>
    </PublicLayout>
  );
}
