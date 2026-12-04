import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Modal } from "../../components/ui/Modal";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { useAuth } from "../../contexts/AuthContext";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateShort, formatMoney } from "../../lib/format";
import type { EventCategory, EventSummary, PaginatedResponse } from "../../types/api";

const CATEGORIES: EventCategory[] = ["CONCERT", "CONFERENCE", "WORKSHOP", "SPORTS", "OTHER"];

export function OrganizerEventsPage() {
  const { user } = useAuth();
  const isApproved = user?.organizer_status === "APPROVED";

  const [events, setEvents] = useState<EventSummary[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<EventCategory>("CONFERENCE");
  const [venue, setVenue] = useState("");
  const [startsAt, setStartsAt] = useState("");
  const [endsAt, setEndsAt] = useState("");
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const loadEvents = useCallback(async () => {
    if (!isApproved) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest<PaginatedResponse<EventSummary>>("/organizer/events/", {
        params: {
          page,
          status: statusFilter || undefined,
          search: search.trim() || undefined,
        },
      });
      setEvents(data.results);
      setCount(data.count);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [isApproved, page, statusFilter, search]);

  useEffect(() => {
    void loadEvents();
  }, [loadEvents]);

  const handleImageChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    setImageFile(file);
  };

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setFormError("");
    if (!startsAt || !endsAt) {
      setFormError("Start and end date/time are required.");
      return;
    }

    setSubmitting(true);
    try {
      const startIso = new Date(startsAt).toISOString();
      const endIso = new Date(endsAt).toISOString();

      if (imageFile) {
        const fd = new FormData();
        fd.append("title", title.trim());
        fd.append("description", description.trim());
        fd.append("category", category);
        fd.append("venue", venue.trim());
        fd.append("starts_at", startIso);
        fd.append("ends_at", endIso);
        fd.append("image", imageFile);
        await apiRequest("/events/", { method: "POST", body: fd, isFormData: true });
      } else {
        await apiRequest("/events/", {
          method: "POST",
          body: {
            title: title.trim(),
            description: description.trim(),
            category,
            venue: venue.trim(),
            starts_at: startIso,
            ends_at: endIso,
          },
        });
      }

      setCreateOpen(false);
      setTitle("");
      setDescription("");
      setVenue("");
      setStartsAt("");
      setEndsAt("");
      setImageFile(null);
      setPage(1);
      await loadEvents();
    } catch (err) {
      setFormError(extractFieldErrors(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell headerTitle="Organizer Events">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
        <div>
          <h1 className="font-headline text-headline-md text-on-surface">Events</h1>
          <p className="font-body text-body-md text-on-surface-variant mt-xs">
            Create draft events, configure ticket tiers, publish, and monitor stats.
          </p>
        </div>
        {isApproved ? (
          <Button icon="add" onClick={() => setCreateOpen(true)}>
            Create Event
          </Button>
        ) : null}
      </div>

      {!isApproved ? (
        <Alert
          variant="warning"
          message="Your organizer account must be approved by an admin before creating or managing events."
        />
      ) : (
        <>
          <section className="bg-surface border border-outline rounded p-md flex flex-col sm:flex-row gap-md">
            <input
              type="search"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search your events..."
              className="flex-1 min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
            <select
              aria-label="Filter by status"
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
            <Spinner label="Loading events..." />
          ) : events.length === 0 ? (
            <EmptyState
              icon="event_busy"
              title="No events found"
              description="Create your first event to start adding ticket types and selling tickets."
              action={
                <Button icon="add" onClick={() => setCreateOpen(true)}>
                  Create Event
                </Button>
              }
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
                        Schedule & Venue
                      </th>
                      <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                        Status
                      </th>
                      <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                        Remaining
                      </th>
                      <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                        From Price
                      </th>
                      <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                        Action
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-outline">
                    {events.map((ev) => {
                      const badge = statusToBadge(ev.status);
                      return (
                        <tr key={ev.id} className="hover:bg-background/60">
                          <td className="py-md px-lg">
                            <p className="font-title text-title-md text-on-surface">{ev.title}</p>
                            <p className="font-body text-body-sm text-on-surface-variant">
                              {ev.category}
                            </p>
                          </td>
                          <td className="py-md px-lg font-body text-body-sm text-on-surface">
                            <p>{formatDateShort(ev.starts_at)}</p>
                            <p className="text-on-surface-variant">{ev.venue}</p>
                          </td>
                          <td className="py-md px-lg">
                            <Badge variant={badge.variant} icon={badge.icon}>
                              {ev.status}
                            </Badge>
                          </td>
                          <td className="py-md px-lg text-right font-mono text-body-md tabular-nums">
                            {ev.total_remaining}
                          </td>
                          <td className="py-md px-lg text-right font-mono text-body-md tabular-nums">
                            {ev.min_price ? formatMoney(ev.min_price) : "—"}
                          </td>
                          <td className="py-md px-lg text-right">
                            <Link to={`/organizer/events/${ev.id}`}>
                              <Button variant="secondary" icon="tune">
                                Manage
                              </Button>
                            </Link>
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
        </>
      )}

      <Modal
        open={createOpen}
        title="Create New Event"
        onClose={() => setCreateOpen(false)}
        maxWidthClass="max-w-lg"
      >
        <form onSubmit={handleCreate} className="flex flex-col gap-md">
          {formError ? <Alert message={formError} /> : null}

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Event Title</span>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Addis Tech Summit 2026"
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Category</span>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as EventCategory)}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
              >
                {CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Venue</span>
              <input
                type="text"
                required
                value={venue}
                onChange={(e) => setVenue(e.target.value)}
                placeholder="Millennium Hall"
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
              />
            </label>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Starts At</span>
              <input
                type="datetime-local"
                required
                value={startsAt}
                onChange={(e) => setStartsAt(e.target.value)}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
              />
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Ends At</span>
              <input
                type="datetime-local"
                required
                value={endsAt}
                onChange={(e) => setEndsAt(e.target.value)}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
              />
            </label>
          </div>

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Description</span>
            <textarea
              rows={3}
              required
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Event highlights, schedule, and entry notes..."
              className="px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">
              Cover Image (optional, JPEG/PNG/WEBP ≤ 5 MB)
            </span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={handleImageChange}
              className="text-body-sm text-on-surface-variant"
            />
          </label>

          <div className="flex justify-end gap-md pt-sm">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setCreateOpen(false)}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button type="submit" loading={submitting} icon="add">
              Create Draft Event
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
