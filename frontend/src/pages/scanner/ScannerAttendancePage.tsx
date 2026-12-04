import { useCallback, useEffect, useState } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { EmptyState } from "../../components/ui/EmptyState";
import { KpiCard } from "../../components/ui/KpiCard";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateTime } from "../../lib/format";
import type {
  EventAttendanceResponse,
  PaginatedResponse,
  ScannerEvent,
} from "../../types/api";

export function ScannerAttendancePage() {
  const [events, setEvents] = useState<ScannerEvent[]>([]);
  const [selectedEventId, setSelectedEventId] = useState<number | null>(null);
  const [attendance, setAttendance] = useState<EventAttendanceResponse | null>(null);
  const [loadingEvents, setLoadingEvents] = useState(true);
  const [loadingAttendance, setLoadingAttendance] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function loadEvents() {
      try {
        const res = await apiRequest<PaginatedResponse<ScannerEvent>>("/scanner/events/");
        if (active) {
          setEvents(res.results);
          setSelectedEventId(res.results[0]?.id ?? null);
        }
      } catch (err) {
        if (active) setError(extractFieldErrors(err));
      } finally {
        if (active) setLoadingEvents(false);
      }
    }
    void loadEvents();
    return () => {
      active = false;
    };
  }, []);

  const loadAttendance = useCallback(async (eventId: number) => {
    setLoadingAttendance(true);
    setError("");
    try {
      const res = await apiRequest<EventAttendanceResponse>(
        `/scanner/events/${eventId}/attendance/`,
      );
      setAttendance(res);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoadingAttendance(false);
    }
  }, []);

  useEffect(() => {
    if (selectedEventId !== null) {
      void loadAttendance(selectedEventId);
    }
  }, [selectedEventId, loadAttendance]);

  return (
    <AppShell headerTitle="Event Attendance">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">
          Attendance Roster
        </h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          Live check-in counts and scan timestamps (revenue figures are hidden from gate scanners).
        </p>
      </div>

      {error ? <Alert message={error} /> : null}

      {loadingEvents ? (
        <Spinner label="Loading assigned events..." />
      ) : events.length === 0 ? (
        <EmptyState
          icon="fact_check"
          title="No assigned events"
          description="Events assigned to your scanner account will appear here."
        />
      ) : (
        <>
          <section className="bg-surface border border-outline rounded p-md">
            <label className="flex flex-col gap-xs max-w-md">
              <span className="font-label text-label-md">Select Event</span>
              <select
                aria-label="Select event for attendance"
                value={selectedEventId ?? ""}
                onChange={(e) => setSelectedEventId(Number(e.target.value))}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
              >
                {events.map((ev) => (
                  <option key={ev.id} value={ev.id}>
                    {ev.title} — {ev.venue}
                  </option>
                ))}
              </select>
            </label>
          </section>

          {loadingAttendance ? (
            <Spinner label="Loading attendance records..." />
          ) : attendance ? (
            <>
              <section className="grid grid-cols-1 sm:grid-cols-3 gap-lg">
                <KpiCard
                  label="Total Tickets Sold"
                  value={String(attendance.summary.total_tickets_sold)}
                />
                <KpiCard
                  label="Checked In"
                  value={String(attendance.summary.checked_in_count)}
                  highlighted
                />
                <KpiCard
                  label="Remaining to Check In"
                  value={String(attendance.summary.remaining_to_check_in)}
                />
              </section>

              <section className="bg-surface border border-outline rounded overflow-hidden">
                <div className="p-lg border-b border-outline">
                  <h2 className="font-title text-title-lg text-on-surface">
                    Check-In Log ({attendance.event.title})
                  </h2>
                </div>
                {attendance.check_ins.length === 0 ? (
                  <div className="p-lg font-body text-body-md text-on-surface-variant">
                    No tickets scanned yet for this event.
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr className="border-b border-outline bg-background">
                          <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                            Ticket Number
                          </th>
                          <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                            Tier
                          </th>
                          <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                            Scanned By
                          </th>
                          <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                            Checked In At
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-outline">
                        {attendance.check_ins.map((c) => (
                          <tr key={c.id}>
                            <td className="py-md px-lg font-mono text-body-sm">
                              {c.ticket_number}
                            </td>
                            <td className="py-md px-lg font-body text-body-md">
                              {c.ticket_type}
                            </td>
                            <td className="py-md px-lg font-body text-body-sm text-on-surface-variant">
                              {c.scanner_name} ({c.scanner_email})
                            </td>
                            <td className="py-md px-lg font-body text-body-sm">
                              {formatDateTime(c.checked_in_at)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            </>
          ) : null}
        </>
      )}
    </AppShell>
  );
}
