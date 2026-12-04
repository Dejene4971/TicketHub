import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateTime, formatMoney } from "../../lib/format";
import type { BookingListItem, BookingStatus, PaginatedResponse } from "../../types/api";

export function MyBookingsPage() {
  const [bookings, setBookings] = useState<BookingListItem[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<BookingStatus | "">("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    void (async () => {
      try {
        const res = await apiRequest<PaginatedResponse<BookingListItem>>("/bookings/", {
          params: {
            page,
            status: statusFilter || undefined,
          },
        });
        if (active) {
          setBookings(res.results);
          setCount(res.count);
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
  }, [page, statusFilter]);

  return (
    <AppShell headerTitle="My Bookings">
      <div className="flex flex-wrap items-center justify-between gap-md">
        <h1 className="font-headline text-headline-lg text-on-surface">My Bookings</h1>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as BookingStatus | "");
            setPage(1);
          }}
          className="min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-md text-on-surface"
        >
          <option value="">All statuses</option>
          <option value="PENDING">Pending</option>
          <option value="CONFIRMED">Confirmed</option>
          <option value="FAILED">Failed</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </div>

      {error ? <Alert message={error} onDismiss={() => setError(null)} /> : null}

      {loading ? (
        <Spinner />
      ) : bookings.length === 0 ? (
        <EmptyState
          icon="receipt_long"
          title="No bookings yet"
          description="Browse upcoming events to reserve tickets."
          action={
            <Link to="/events">
              <Button variant="primary">Browse events</Button>
            </Link>
          }
        />
      ) : (
        <>
          <div className="bg-surface border border-outline rounded overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead className="bg-surface-variant border-b border-outline">
                  <tr>
                    <th className="px-lg py-md font-label text-label-md text-on-surface-variant">Reference</th>
                    <th className="px-lg py-md font-label text-label-md text-on-surface-variant">Event</th>
                    <th className="px-lg py-md font-label text-label-md text-on-surface-variant">Created</th>
                    <th className="px-lg py-md font-label text-label-md text-on-surface-variant text-right">Total</th>
                    <th className="px-lg py-md font-label text-label-md text-on-surface-variant">Status</th>
                    <th className="px-lg py-md font-label text-label-md text-on-surface-variant text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline">
                  {bookings.map((b) => {
                    const badge = statusToBadge(b.status);
                    return (
                      <tr key={b.id}>
                        <td className="px-lg py-md font-mono text-mono-md text-on-surface">{b.reference}</td>
                        <td className="px-lg py-md font-body text-body-md text-on-surface">{b.event_title}</td>
                        <td className="px-lg py-md font-body text-body-sm text-on-surface-variant">
                          {formatDateTime(b.created_at)}
                        </td>
                        <td className="px-lg py-md font-body text-body-md text-on-surface text-right tabular-nums">
                          {formatMoney(b.total_amount)}
                        </td>
                        <td className="px-lg py-md">
                          <Badge variant={badge.variant} icon={badge.icon}>
                            {b.status}
                          </Badge>
                        </td>
                        <td className="px-lg py-md text-right">
                          <Link to={`/attendee/bookings/${b.id}`}>
                            <Button variant="secondary">
                              {b.status === "PENDING" ? "Complete Payment" : "View"}
                            </Button>
                          </Link>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination count={count} page={page} onPageChange={setPage} />
        </>
      )}
    </AppShell>
  );
}
