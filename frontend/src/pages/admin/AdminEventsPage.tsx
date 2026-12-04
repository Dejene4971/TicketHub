import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateShort, formatMoney } from "../../lib/format";
import type { EventCategory, EventSummary, PaginatedResponse } from "../../types/api";

const CATEGORIES: EventCategory[] = ["CONCERT", "CONFERENCE", "WORKSHOP", "SPORTS", "OTHER"];

export function AdminEventsPage() {
  const [events, setEvents] = useState<EventSummary[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadEvents = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<PaginatedResponse<EventSummary>>("/admin/events/", {
        params: {
          page,
          status: statusFilter || undefined,
          category: categoryFilter || undefined,
          search: search.trim() || undefined,
        },
      });
      setEvents(res.results);
      setCount(res.count);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, categoryFilter, search]);

  useEffect(() => {
    void loadEvents();
  }, [loadEvents]);

  return (
    <AppShell headerTitle="All Platform Events">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">All Events</h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          Inspect all draft, published, and cancelled events across organizers.
        </p>
      </div>

      <section className="bg-surface border border-outline rounded p-md flex flex-col sm:flex-row gap-md">
        <input
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          placeholder="Search event, venue, or organizer..."
          className="flex-1 min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        />
        <select
          aria-label="Filter category"
          value={categoryFilter}
          onChange={(e) => {
            setCategoryFilter(e.target.value);
            setPage(1);
          }}
          className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        >
          <option value="">All Categories</option>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        >
          <option value="">All Statuses</option>
          <option value="DRAFT">Draft</option>
          <option value="PUBLISHED">Published</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </section>

      {error ? <Alert message={error} /> : null}

      {loading ? (
        <Spinner label="Loading platform events..." />
      ) : events.length === 0 ? (
        <EmptyState
          icon="event"
          title="No events found"
          description="No events match your active filters."
        />
      ) : (
        <section className="bg-surface border border-outline rounded overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-outline bg-background">
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Event
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Organizer
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Schedule & Venue
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Status
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                    From Price
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                    View
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline">
                {events.map((ev) => {
                  const badge = statusToBadge(ev.status);
                  return (
                    <tr key={ev.id}>
                      <td className="py-md px-lg">
                        <p className="font-title text-title-md text-on-surface">{ev.title}</p>
                        <p className="font-body text-body-sm text-on-surface-variant">
                          {ev.category}
                        </p>
                      </td>
                      <td className="py-md px-lg font-body text-body-md text-on-surface">
                        {ev.organizer_name}
                      </td>
                      <td className="py-md px-lg font-body text-body-sm">
                        <p>{formatDateShort(ev.starts_at)}</p>
                        <p className="text-on-surface-variant">{ev.venue}</p>
                      </td>
                      <td className="py-md px-lg">
                        <Badge variant={badge.variant} icon={badge.icon}>
                          {ev.status}
                        </Badge>
                      </td>
                      <td className="py-md px-lg text-right font-mono tabular-nums">
                        {ev.min_price ? formatMoney(ev.min_price) : "—"}
                      </td>
                      <td className="py-md px-lg text-right">
                        {ev.status === "PUBLISHED" ? (
                          <Link to={`/events/${ev.id}`}>
                            <Button variant="ghost" icon="open_in_new">
                              Public Page
                            </Button>
                          </Link>
                        ) : (
                          <span className="font-body text-body-sm text-on-surface-variant">
                            —
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Pagination count={count} page={page} onPageChange={setPage} />
        </section>
      )}
    </AppShell>
  );
}
