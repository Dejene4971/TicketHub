import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { KpiCard } from "../../components/ui/KpiCard";
import { Modal } from "../../components/ui/Modal";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import {
  formatDateTime,
  formatMoney,
  resolveMediaUrl,
  toDatetimeLocalValue,
} from "../../lib/format";
import type {
  EventAttendanceResponse,
  EventCategory,
  EventDetail,
  OrganizerEventStats,
  TicketType,
} from "../../types/api";

const CATEGORIES: EventCategory[] = ["CONCERT", "CONFERENCE", "WORKSHOP", "SPORTS", "OTHER"];

export function OrganizerEventManagePage() {
  const { id } = useParams<{ id: string }>();
  const [event, setEvent] = useState<EventDetail | null>(null);
  const [stats, setStats] = useState<OrganizerEventStats | null>(null);
  const [attendance, setAttendance] = useState<EventAttendanceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [activeTab, setActiveTab] = useState<"details" | "tickets" | "stats" | "attendance">(
    "tickets",
  );

  // Event edit state
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<EventCategory>("CONFERENCE");
  const [venue, setVenue] = useState("");
  const [startsAt, setStartsAt] = useState("");
  const [endsAt, setEndsAt] = useState("");
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [savingEvent, setSavingEvent] = useState(false);

  // TicketType modal state
  const [ttModalOpen, setTtModalOpen] = useState(false);
  const [editingTt, setEditingTt] = useState<TicketType | null>(null);
  const [ttName, setTtName] = useState("");
  const [ttPrice, setTtPrice] = useState("");
  const [ttQuantity, setTtQuantity] = useState("100");
  const [ttSaleStart, setTtSaleStart] = useState("");
  const [ttSaleEnd, setTtSaleEnd] = useState("");
  const [ttMaxPerPurchase, setTtMaxPerPurchase] = useState("5");
  const [savingTt, setSavingTt] = useState(false);
  const [ttError, setTtError] = useState("");

  const loadAll = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError("");
    try {
      const [ev, st, att] = await Promise.all([
        apiRequest<EventDetail>(`/events/${id}/`),
        apiRequest<OrganizerEventStats>(`/organizer/events/${id}/stats/`),
        apiRequest<EventAttendanceResponse>(`/scanner/events/${id}/attendance/`),
      ]);
      setEvent(ev);
      setStats(st);
      setAttendance(att);

      setTitle(ev.title);
      setDescription(ev.description);
      setCategory(ev.category);
      setVenue(ev.venue);
      setStartsAt(toDatetimeLocalValue(ev.starts_at));
      setEndsAt(toDatetimeLocalValue(ev.ends_at));
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSaveEvent = async (e: FormEvent) => {
    e.preventDefault();
    if (!id) return;
    setSavingEvent(true);
    setError("");
    setSuccessMsg("");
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
        await apiRequest(`/events/${id}/`, { method: "PATCH", body: fd, isFormData: true });
      } else {
        await apiRequest(`/events/${id}/`, {
          method: "PATCH",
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
      setImageFile(null);
      setSuccessMsg("Event details updated.");
      await loadAll();
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setSavingEvent(false);
    }
  };

  const handlePublish = async () => {
    if (!id) return;
    setError("");
    setSuccessMsg("");
    try {
      await apiRequest(`/events/${id}/publish/`, { method: "POST" });
      setSuccessMsg("Event is now PUBLISHED and visible for ticket sales.");
      await loadAll();
    } catch (err) {
      setError(extractFieldErrors(err));
    }
  };

  const handleCancel = async () => {
    if (!id) return;
    setError("");
    setSuccessMsg("");
    try {
      await apiRequest(`/events/${id}/cancel/`, { method: "POST" });
      setSuccessMsg(
        "Event cancelled. New sales are blocked and gate scans will reject with EVENT_CANCELLED.",
      );
      await loadAll();
    } catch (err) {
      setError(extractFieldErrors(err));
    }
  };

  const openCreateTicketType = () => {
    setEditingTt(null);
    setTtName("");
    setTtPrice("500.00");
    setTtQuantity("100");
    const now = new Date();
    setTtSaleStart(toDatetimeLocalValue(now.toISOString()));
    setTtSaleEnd(startsAt || toDatetimeLocalValue(new Date(now.getTime() + 86400000).toISOString()));
    setTtMaxPerPurchase("5");
    setTtError("");
    setTtModalOpen(true);
  };

  const openEditTicketType = (tt: TicketType) => {
    setEditingTt(tt);
    setTtName(tt.name);
    setTtPrice(tt.price);
    setTtQuantity(String(tt.total_quantity));
    setTtSaleStart(toDatetimeLocalValue(tt.sale_start));
    setTtSaleEnd(toDatetimeLocalValue(tt.sale_end));
    setTtMaxPerPurchase(String(tt.max_per_purchase));
    setTtError("");
    setTtModalOpen(true);
  };

  const handleSaveTicketType = async (e: FormEvent) => {
    e.preventDefault();
    if (!id) return;
    setTtError("");
    setSavingTt(true);
    try {
      const payload = {
        name: ttName.trim(),
        price: ttPrice.trim(),
        total_quantity: Number(ttQuantity),
        sale_start: new Date(ttSaleStart).toISOString(),
        sale_end: new Date(ttSaleEnd).toISOString(),
        max_per_purchase: Number(ttMaxPerPurchase),
      };
      if (editingTt) {
        await apiRequest(`/events/${id}/ticket-types/${editingTt.id}/`, {
          method: "PATCH",
          body: payload,
        });
      } else {
        await apiRequest(`/events/${id}/ticket-types/`, {
          method: "POST",
          body: payload,
        });
      }
      setTtModalOpen(false);
      setSuccessMsg(editingTt ? "Ticket type updated." : "Ticket type added.");
      await loadAll();
    } catch (err) {
      setTtError(extractFieldErrors(err));
    } finally {
      setSavingTt(false);
    }
  };

  const handleDeleteTicketType = async (ttId: number) => {
    if (!id) return;
    setError("");
    setSuccessMsg("");
    try {
      await apiRequest(`/events/${id}/ticket-types/${ttId}/`, { method: "DELETE" });
      setSuccessMsg("Ticket type deleted.");
      await loadAll();
    } catch (err) {
      setError(extractFieldErrors(err));
    }
  };

  if (loading) {
    return (
      <AppShell headerTitle="Manage Event">
        <Spinner label="Loading event console..." />
      </AppShell>
    );
  }

  if (!event) {
    return (
      <AppShell headerTitle="Manage Event">
        <Alert message={error || "Event not found."} />
        <Link to="/organizer/events">
          <Button variant="secondary" icon="arrow_back">
            Back to Events
          </Button>
        </Link>
      </AppShell>
    );
  }

  const badge = statusToBadge(event.status);
  const coverUrl = resolveMediaUrl(event.image);

  return (
    <AppShell headerTitle={event.title}>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
        <div className="flex flex-col gap-xs">
          <Link
            to="/organizer/events"
            className="inline-flex items-center gap-xs font-label text-label-md text-primary hover:underline"
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              arrow_back
            </span>
            Back to Organizer Events
          </Link>
          <div className="flex items-center gap-sm flex-wrap">
            <h1 className="font-headline text-headline-md text-on-surface">{event.title}</h1>
            <Badge variant={badge.variant} icon={badge.icon}>
              {event.status}
            </Badge>
          </div>
          <p className="font-body text-body-sm text-on-surface-variant">
            {formatDateTime(event.starts_at)} • {event.venue}
          </p>
        </div>

        <div className="flex items-center gap-sm">
          {event.status === "DRAFT" ? (
            <Button icon="publish" onClick={() => void handlePublish()}>
              Publish Event
            </Button>
          ) : null}
          {event.status !== "CANCELLED" ? (
            <Button variant="danger" icon="cancel" onClick={() => void handleCancel()}>
              Cancel Event
            </Button>
          ) : null}
        </div>
      </div>

      {error ? <Alert message={error} onDismiss={() => setError("")} /> : null}
      {successMsg ? (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg("")} />
      ) : null}

      {/* Tabs */}
      <div className="flex flex-wrap gap-xs border-b border-outline">
        {(
          [
            { key: "tickets", label: "Ticket Tiers", icon: "confirmation_number" },
            { key: "stats", label: "Sales Stats", icon: "analytics" },
            { key: "attendance", label: "Attendance Log", icon: "fact_check" },
            { key: "details", label: "Event Details", icon: "edit_note" },
          ] as const
        ).map((tab) => (
          <button
            key={tab.key}
            type="button"
            onClick={() => setActiveTab(tab.key)}
            className={`inline-flex items-center gap-xs px-md py-sm font-label text-label-md border-b-2 transition-colors ${
              activeTab === tab.key
                ? "border-primary text-primary"
                : "border-transparent text-on-surface-variant hover:text-on-surface"
            }`}
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              {tab.icon}
            </span>
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "tickets" ? (
        <section className="bg-surface border border-outline rounded p-lg flex flex-col gap-md">
          <div className="flex items-center justify-between gap-md">
            <div>
              <h2 className="font-title text-title-lg text-on-surface">Ticket Types</h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Add at least one ticket tier before publishing your event.
              </p>
            </div>
            {event.status !== "CANCELLED" ? (
              <Button icon="add" onClick={openCreateTicketType}>
                Add Ticket Type
              </Button>
            ) : null}
          </div>

          {event.ticket_types.length === 0 ? (
            <p className="font-body text-body-md text-on-surface-variant py-md">
              No ticket types added yet.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-outline bg-background">
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant">
                      Tier
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant text-right">
                      Price
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant text-right">
                      Sold / Capacity
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant">
                      Sale Window
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant">
                      Status
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant text-right">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline">
                  {event.ticket_types.map((tt) => {
                    const ttBadge = statusToBadge(tt.sale_status);
                    return (
                      <tr key={tt.id}>
                        <td className="py-sm px-md">
                          <p className="font-title text-title-md">{tt.name}</p>
                          <p className="font-body text-body-sm text-on-surface-variant">
                            Max {tt.max_per_purchase}/order
                          </p>
                        </td>
                        <td className="py-sm px-md text-right font-mono font-semibold tabular-nums">
                          {formatMoney(tt.price)}
                        </td>
                        <td className="py-sm px-md text-right font-mono tabular-nums">
                          {tt.sold_quantity} / {tt.total_quantity} ({tt.remaining} left)
                        </td>
                        <td className="py-sm px-md font-body text-body-sm text-on-surface-variant">
                          <div>{formatDateTime(tt.sale_start)}</div>
                          <div>→ {formatDateTime(tt.sale_end)}</div>
                        </td>
                        <td className="py-sm px-md">
                          <Badge variant={ttBadge.variant} icon={ttBadge.icon}>
                            {tt.sale_status}
                          </Badge>
                        </td>
                        <td className="py-sm px-md text-right">
                          <div className="inline-flex gap-xs">
                            <Button
                              variant="ghost"
                              icon="edit"
                              onClick={() => openEditTicketType(tt)}
                            >
                              Edit
                            </Button>
                            {tt.sold_quantity === 0 ? (
                              <Button
                                variant="ghost"
                                icon="delete"
                                onClick={() => void handleDeleteTicketType(tt.id)}
                              >
                                Delete
                              </Button>
                            ) : null}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      ) : null}

      {activeTab === "stats" && stats ? (
        <div className="flex flex-col gap-lg">
          <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-md">
            <KpiCard
              label="Total Sold"
              value={String(stats.total_sold)}
              sublabel={`of ${stats.total_capacity} capacity`}
              highlighted
            />
            <KpiCard label="Remaining" value={String(stats.total_remaining)} />
            <KpiCard
              label="Channel Split"
              value={`${stats.online_sold} / ${stats.pos_sold}`}
              sublabel="Online / POS tickets"
            />
            <KpiCard
              label="Checked In"
              value={String(stats.checked_in_count)}
              sublabel="Scanned at venue"
            />
          </section>

          <section className="bg-surface border border-outline rounded overflow-hidden">
            <div className="p-lg border-b border-outline">
              <h2 className="font-title text-title-lg text-on-surface">
                Per-Ticket-Type Breakdown
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-outline bg-background">
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant">
                      Ticket Type
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant text-right">
                      Capacity
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant text-right">
                      Online
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant text-right">
                      POS
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant text-right">
                      Remaining
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant text-right">
                      Checked In
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline">
                  {stats.by_ticket_type.map((row) => (
                    <tr key={row.ticket_type_id}>
                      <td className="py-sm px-md font-title text-title-md">{row.name}</td>
                      <td className="py-sm px-md text-right font-mono tabular-nums">
                        {row.total_quantity}
                      </td>
                      <td className="py-sm px-md text-right font-mono tabular-nums">
                        {row.online_sold}
                      </td>
                      <td className="py-sm px-md text-right font-mono tabular-nums">
                        {row.pos_sold}
                      </td>
                      <td className="py-sm px-md text-right font-mono tabular-nums">
                        {row.remaining}
                      </td>
                      <td className="py-sm px-md text-right font-mono tabular-nums">
                        {row.checked_in_count}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      ) : null}

      {activeTab === "attendance" && attendance ? (
        <section className="bg-surface border border-outline rounded p-lg flex flex-col gap-md">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-md">
            <KpiCard
              label="Total Sold"
              value={String(attendance.summary.total_tickets_sold)}
            />
            <KpiCard
              label="Checked In"
              value={String(attendance.summary.checked_in_count)}
              highlighted
            />
            <KpiCard
              label="Remaining to Arrive"
              value={String(attendance.summary.remaining_to_check_in)}
            />
          </div>

          {attendance.check_ins.length === 0 ? (
            <p className="font-body text-body-md text-on-surface-variant">
              No tickets scanned yet.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-outline bg-background">
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant">
                      Ticket Number
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant">
                      Tier
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant">
                      Scanner
                    </th>
                    <th className="py-sm px-md font-label text-label-md text-on-surface-variant">
                      Checked In At
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline">
                  {attendance.check_ins.map((c) => (
                    <tr key={c.id}>
                      <td className="py-sm px-md font-mono text-body-sm">{c.ticket_number}</td>
                      <td className="py-sm px-md font-body text-body-sm">{c.ticket_type}</td>
                      <td className="py-sm px-md font-body text-body-sm">
                        {c.scanner_name} ({c.scanner_email})
                      </td>
                      <td className="py-sm px-md font-body text-body-sm text-on-surface-variant">
                        {formatDateTime(c.checked_in_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      ) : null}

      {activeTab === "details" ? (
        <section className="bg-surface border border-outline rounded p-xl max-w-2xl">
          <form onSubmit={handleSaveEvent} className="flex flex-col gap-md">
            {coverUrl ? (
              <img
                src={coverUrl}
                alt={event.title}
                className="w-full h-48 object-cover rounded border border-outline"
              />
            ) : null}

            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Event Title</span>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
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
                rows={4}
                required
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="px-md py-sm rounded border border-outline bg-background text-body-md"
              />
            </label>

            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Replace Cover Image</span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e: ChangeEvent<HTMLInputElement>) =>
                  setImageFile(e.target.files?.[0] ?? null)
                }
                className="text-body-sm text-on-surface-variant"
              />
            </label>

            <div className="pt-sm">
              <Button type="submit" loading={savingEvent} icon="save">
                Save Changes
              </Button>
            </div>
          </form>
        </section>
      ) : null}

      <Modal
        open={ttModalOpen}
        title={editingTt ? `Edit ${editingTt.name}` : "Add Ticket Type"}
        onClose={() => setTtModalOpen(false)}
      >
        <form onSubmit={handleSaveTicketType} className="flex flex-col gap-md">
          {ttError ? <Alert message={ttError} /> : null}

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Tier Name</span>
            <input
              type="text"
              required
              value={ttName}
              onChange={(e) => setTtName(e.target.value)}
              placeholder="VIP / Early Bird / Regular"
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Price (ETB)</span>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={ttPrice}
                onChange={(e) => setTtPrice(e.target.value)}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md font-mono"
              />
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Quantity</span>
              <input
                type="number"
                min={editingTt ? editingTt.sold_quantity || 1 : 1}
                required
                value={ttQuantity}
                onChange={(e) => setTtQuantity(e.target.value)}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md font-mono"
              />
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Max / Order</span>
              <input
                type="number"
                min="1"
                required
                value={ttMaxPerPurchase}
                onChange={(e) => setTtMaxPerPurchase(e.target.value)}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md font-mono"
              />
            </label>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Sale Start</span>
              <input
                type="datetime-local"
                required
                value={ttSaleStart}
                onChange={(e) => setTtSaleStart(e.target.value)}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
              />
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Sale End</span>
              <input
                type="datetime-local"
                required
                value={ttSaleEnd}
                onChange={(e) => setTtSaleEnd(e.target.value)}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
              />
            </label>
          </div>

          <div className="flex justify-end gap-md pt-sm">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setTtModalOpen(false)}
              disabled={savingTt}
            >
              Cancel
            </Button>
            <Button type="submit" loading={savingTt} icon="save">
              {editingTt ? "Save Tier" : "Create Tier"}
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
