import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PublicLayout } from "../../components/layout/PublicNavbar";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateTime, formatMoney, resolveMediaUrl } from "../../lib/format";
import type { EventCategory, EventSummary, PaginatedResponse } from "../../types/api";

const CATEGORIES: Array<{ value: string; label: string }> = [
  { value: "", label: "All categories" },
  { value: "CONCERT", label: "Concert" },
  { value: "CONFERENCE", label: "Conference" },
  { value: "WORKSHOP", label: "Workshop" },
  { value: "SPORTS", label: "Sports" },
  { value: "OTHER", label: "Other" },
];

export function EventsListPage() {
  const [events, setEvents] = useState<EventSummary[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<EventCategory | "">("");
  const [startsAfter, setStartsAfter] = useState("");
  const [startsBefore, setStartsBefore] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    void (async () => {
      try {
        const res = await apiRequest<PaginatedResponse<EventSummary>>("/events/", {
          auth: false,
          params: {
            page,
            search: search.trim() || undefined,
            category: category || undefined,
            starts_after: startsAfter ? new Date(startsAfter).toISOString() : undefined,
            starts_before: startsBefore ? new Date(startsBefore).toISOString() : undefined,
          },
        });
        if (active) {
          setEvents(res.results);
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
  }, [page, search, category, startsAfter, startsBefore]);

  const handleResetFilters = () => {
    setSearch("");
    setCategory("");
    setStartsAfter("");
    setStartsBefore("");
    setPage(1);
  };

  return (
    <PublicLayout>
      <div className="flex flex-wrap items-center justify-between gap-md">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">
            Upcoming Events
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Browse published events and purchase electronic QR tickets
          </p>
        </div>
      </div>

      {/* Filters */}
      <section className="bg-surface border border-outline rounded p-lg grid grid-cols-1 md:grid-cols-5 gap-md items-end">
        <label className="flex flex-col gap-xs md:col-span-2">
          <span className="font-label text-label-sm text-on-surface-variant">Search by title</span>
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search events..."
            className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-md text-on-surface"
          />
        </label>
        <label className="flex flex-col gap-xs">
          <span className="font-label text-label-sm text-on-surface-variant">Category</span>
          <select
            value={category}
            onChange={(e) => {
              setCategory(e.target.value as EventCategory | "");
              setPage(1);
            }}
            className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-md text-on-surface"
          >
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-xs">
          <span className="font-label text-label-sm text-on-surface-variant">Starts after</span>
          <input
            type="date"
            value={startsAfter}
            onChange={(e) => {
              setStartsAfter(e.target.value);
              setPage(1);
            }}
            className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-md text-on-surface"
          />
        </label>
        <div className="flex items-center gap-sm">
          <label className="flex flex-col gap-xs flex-1">
            <span className="font-label text-label-sm text-on-surface-variant">Starts before</span>
            <input
              type="date"
              value={startsBefore}
              onChange={(e) => {
                setStartsBefore(e.target.value);
                setPage(1);
              }}
              className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-md text-on-surface"
            />
          </label>
          <Button variant="ghost" onClick={handleResetFilters}>
            Reset
          </Button>
        </div>
      </section>

      {error ? <Alert message={error} onDismiss={() => setError(null)} /> : null}

      {loading ? (
        <Spinner label="Loading events..." />
      ) : events.length === 0 ? (
        <EmptyState
          icon="event_busy"
          title="No published events found"
          description="Try adjusting your search or date filters."
          action={<Button variant="secondary" onClick={handleResetFilters}>Clear filters</Button>}
        />
      ) : (
        <>
          <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-lg">
            {events.map((ev) => {
              const imageUrl = resolveMediaUrl(ev.image);
              return (
                <article
                  key={ev.id}
                  className="bg-surface border border-outline rounded overflow-hidden flex flex-col justify-between"
                >
                  <div>
                    {imageUrl ? (
                      <img
                        src={imageUrl}
                        alt={ev.title}
                        className="w-full h-[160px] object-cover border-b border-outline"
                      />
                    ) : (
                      <div className="w-full h-[120px] bg-surface-variant border-b border-outline flex items-center justify-center text-on-surface-variant">
                        <span className="material-symbols-outlined text-[36px]" aria-hidden="true">
                          event
                        </span>
                      </div>
                    )}
                    <div className="p-lg flex flex-col gap-sm">
                      <div className="flex items-center justify-between gap-sm">
                        <Badge variant="primary">{ev.category}</Badge>
                        <span className="font-body text-body-sm text-on-surface-variant tabular-nums">
                          {ev.total_remaining} left
                        </span>
                      </div>
                      <h2 className="font-title text-title-md text-on-surface">{ev.title}</h2>
                      <p className="font-body text-body-sm text-on-surface-variant line-clamp-2">
                        {ev.description}
                      </p>
                      <div className="text-body-sm text-on-surface-variant flex flex-col gap-xs pt-xs">
                        <span>{ev.venue}</span>
                        <span>{formatDateTime(ev.starts_at)}</span>
                        <span>By {ev.organizer_name}</span>
                      </div>
                    </div>
                  </div>
                  <div className="px-lg py-md border-t border-outline bg-background flex items-center justify-between gap-sm">
                    <span className="font-title text-title-md text-on-surface tabular-nums">
                      {ev.min_price !== null ? `From ${formatMoney(ev.min_price)}` : "Free / TBA"}
                    </span>
                    <Link to={`/events/${ev.id}`}>
                      <Button variant="primary">View tickets</Button>
                    </Link>
                  </div>
                </article>
              );
            })}
          </section>
          <Pagination count={count} page={page} onPageChange={setPage} />
        </>
      )}
    </PublicLayout>
  );
}
