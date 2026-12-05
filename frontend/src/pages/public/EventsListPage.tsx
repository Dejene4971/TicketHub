import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PublicLayout } from "../../components/layout/PublicNavbar";
import { Alert } from "../../components/ui/Alert";
import { Badge, type BadgeVariant } from "../../components/ui/Badge";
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

type SortOption = "starts_at" | "-starts_at" | "title" | "-created_at";

const SORT_OPTIONS: Array<{ value: SortOption; label: string }> = [
  { value: "starts_at", label: "Date: Soonest first" },
  { value: "-starts_at", label: "Date: Latest first" },
  { value: "title", label: "Title: A to Z" },
  { value: "-created_at", label: "Recently added" },
];

const CATEGORY_TINT: Record<
  EventCategory,
  { bgClass: string; textClass: string; icon: string }
> = {
  CONCERT: { bgClass: "bg-indigo-50", textClass: "text-indigo-900", icon: "music_note" },
  CONFERENCE: { bgClass: "bg-blue-50", textClass: "text-blue-900", icon: "groups" },
  WORKSHOP: { bgClass: "bg-amber-50", textClass: "text-amber-900", icon: "build" },
  SPORTS: { bgClass: "bg-emerald-50", textClass: "text-emerald-900", icon: "sports_soccer" },
  OTHER: { bgClass: "bg-slate-100", textClass: "text-slate-800", icon: "event" },
};

function getAvailabilityBadge(totalRemaining: number): {
  label: string;
  variant: BadgeVariant;
  icon: string;
} {
  if (totalRemaining <= 0) {
    return { label: "Sold out", variant: "error", icon: "cancel" };
  }
  if (totalRemaining <= 10) {
    return { label: "Few left", variant: "warning", icon: "schedule" };
  }
  return { label: "Available", variant: "success", icon: "check_circle" };
}

export function EventsListPage() {
  const [events, setEvents] = useState<EventSummary[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<EventCategory | "">("");
  const [startsAfter, setStartsAfter] = useState("");
  const [startsBefore, setStartsBefore] = useState("");
  const [ordering, setOrdering] = useState<SortOption>("starts_at");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const hasActiveFilters = Boolean(
    search.trim() || category || startsAfter || startsBefore || ordering !== "starts_at",
  );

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
            ordering: ordering || undefined,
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
  }, [page, search, category, startsAfter, startsBefore, ordering]);

  const handleResetFilters = () => {
    setSearch("");
    setCategory("");
    setStartsAfter("");
    setStartsBefore("");
    setOrdering("starts_at");
    setPage(1);
  };

  const controlClassName =
    "w-full h-[40px] px-md py-xs rounded border border-outline-strong bg-surface text-body-md text-on-surface placeholder:text-[#4B5563] focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary";

  return (
    <PublicLayout>
      <div className="flex flex-wrap items-center justify-between gap-md">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">
            Upcoming Events
          </h1>
          <p className="font-body text-body-md text-on-surface-variant mt-xs">
            Browse published events and purchase electronic QR tickets
          </p>
        </div>
      </div>

      {/* Filters */}
      <section
        aria-label="Filter events"
        className="bg-surface border border-outline rounded p-lg flex flex-col gap-md"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-md items-end">
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-sm text-on-surface-variant">
              Search by title
            </span>
            <input
              type="search"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search events..."
              className={controlClassName}
            />
          </label>

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-sm text-on-surface-variant">
              Category
            </span>
            <select
              aria-label="Category"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value as EventCategory | "");
                setPage(1);
              }}
              className={controlClassName}
            >
              {CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-sm text-on-surface-variant">
              Starts after
            </span>
            <input
              type="date"
              value={startsAfter}
              onChange={(e) => {
                setStartsAfter(e.target.value);
                setPage(1);
              }}
              className={controlClassName}
            />
          </label>

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-sm text-on-surface-variant">
              Starts before
            </span>
            <input
              type="date"
              value={startsBefore}
              onChange={(e) => {
                setStartsBefore(e.target.value);
                setPage(1);
              }}
              className={controlClassName}
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-md pt-sm border-t border-outline">
          <div className="flex items-center gap-sm">
            <p className="font-body text-body-md text-on-surface-variant tabular-nums">
              {loading ? "Updating results..." : `${count} ${count === 1 ? "event" : "events"} found`}
            </p>
            {hasActiveFilters ? (
              <Button
                variant="ghost"
                onClick={handleResetFilters}
                className="!min-h-0 h-8 px-sm text-label-md"
              >
                Reset
              </Button>
            ) : null}
          </div>

          <label className="flex items-center gap-sm">
            <span className="font-label text-label-sm text-on-surface-variant whitespace-nowrap">
              Sort by
            </span>
            <select
              aria-label="Sort events"
              value={ordering}
              onChange={(e) => {
                setOrdering(e.target.value as SortOption);
                setPage(1);
              }}
              className="h-[36px] px-md rounded border border-outline-strong bg-surface text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>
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
          action={
            <Button variant="secondary" onClick={handleResetFilters}>
              Clear filters
            </Button>
          }
        />
      ) : (
        <>
          <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-lg">
            {events.map((ev) => {
              const imageUrl = resolveMediaUrl(ev.image);
              const tint = CATEGORY_TINT[ev.category] ?? CATEGORY_TINT.OTHER;
              const availability = getAvailabilityBadge(ev.total_remaining);

              return (
                <Link
                  key={ev.id}
                  to={`/events/${ev.id}`}
                  className="group bg-surface border border-outline rounded-md overflow-hidden flex flex-col transition-all duration-state-change hover:border-primary/60 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                >
                  {imageUrl ? (
                    <div className="w-full aspect-video border-b border-outline overflow-hidden bg-surface-variant">
                      <img
                        src={imageUrl}
                        alt={ev.title}
                        className="w-full h-full object-cover"
                      />
                    </div>
                  ) : (
                    <div
                      aria-hidden="true"
                      className={`w-full aspect-video border-b border-outline flex flex-col items-center justify-center gap-xs ${tint.bgClass} ${tint.textClass}`}
                    >
                      <span
                        className="material-symbols-outlined text-[36px]"
                        aria-hidden="true"
                      >
                        {tint.icon}
                      </span>
                      <span className="font-label text-label-sm tracking-wide uppercase">
                        {ev.category}
                      </span>
                    </div>
                  )}

                  <div className="p-lg flex-1 flex flex-col gap-xs">
                    <div className="flex items-center justify-between gap-sm">
                      <Badge variant="primary">{ev.category}</Badge>
                      <Badge variant={availability.variant} icon={availability.icon}>
                        {availability.label}
                      </Badge>
                    </div>

                    <p className="font-label text-label-sm text-primary mt-xs">
                      {formatDateTime(ev.starts_at)}
                    </p>

                    <h2 className="font-title text-title-md text-on-surface group-hover:text-primary transition-colors">
                      {ev.title}
                    </h2>

                    <p className="font-body text-body-sm text-on-surface-variant line-clamp-2">
                      {ev.description}
                    </p>

                    <div className="mt-auto pt-sm flex flex-col gap-xs">
                      <p className="flex items-center gap-xs font-body text-body-sm text-on-surface">
                        <span
                          className="material-symbols-outlined text-[16px] text-on-surface-variant shrink-0"
                          aria-hidden="true"
                        >
                          location_on
                        </span>
                        <span className="truncate">{ev.venue}</span>
                      </p>
                      <p className="font-body text-body-sm text-on-surface-variant truncate">
                        By {ev.organizer_name}
                      </p>
                    </div>
                  </div>

                  <div className="mt-auto px-lg py-md border-t border-outline bg-background flex items-center justify-between gap-sm">
                    <span className="font-title text-title-md text-on-surface tabular-nums">
                      {ev.min_price !== null ? `From ${formatMoney(ev.min_price)}` : "Free / TBA"}
                    </span>
                    <span className="inline-flex items-center gap-xs font-label text-label-md text-primary group-hover:underline">
                      <span>View tickets</span>
                      <span
                        className="material-symbols-outlined text-[16px]"
                        aria-hidden="true"
                      >
                        arrow_forward
                      </span>
                    </span>
                  </div>
                </Link>
              );
            })}
          </section>
          <Pagination count={count} page={page} onPageChange={setPage} />
        </>
      )}
    </PublicLayout>
  );
}
