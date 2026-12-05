import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Spinner } from "../../components/ui/Spinner";
import { ApiClientError, apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateTime } from "../../lib/format";
import type {
  CheckInBrief,
  PaginatedResponse,
  ScannerEvent,
  TicketScanInfo,
  TicketValidateResponse,
} from "../../types/api";

export function ScannerValidatePage() {
  const [events, setEvents] = useState<ScannerEvent[]>([]);
  const [selectedEventId, setSelectedEventId] = useState<string>("");
  const [identifier, setIdentifier] = useState("");
  const [loadingEvents, setLoadingEvents] = useState(true);
  const [validating, setValidating] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [networkError, setNetworkError] = useState("");
  const [scanResult, setScanResult] = useState<TicketValidateResponse | null>(null);
  const identifierInputRef = useRef<HTMLInputElement | null>(null);

  const loadAssignedEvents = useCallback(async () => {
    setLoadingEvents(true);
    setLoadError("");
    try {
      const res = await apiRequest<PaginatedResponse<ScannerEvent>>("/scanner/events/");
      setEvents(res.results);
    } catch (err) {
      setLoadError(extractFieldErrors(err));
    } finally {
      setLoadingEvents(false);
    }
  }, []);

  useEffect(() => {
    void loadAssignedEvents();
  }, [loadAssignedEvents]);

  const handleValidate = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = identifier.trim();
    if (!trimmed) {
      setNetworkError("");
      setScanResult({
        result: "VALIDATION_ERROR",
        message: "Enter or scan a ticket number or QR token.",
        ticket: null,
        check_in: null,
      });
      identifierInputRef.current?.focus();
      return;
    }

    setValidating(true);
    setNetworkError("");
    setScanResult(null);
    try {
      const body: Record<string, unknown> = { ticket_identifier: trimmed };
      if (selectedEventId) {
        body.event_id = Number(selectedEventId);
      }
      const res = await apiRequest<TicketValidateResponse>("/tickets/validate/", {
        method: "POST",
        body,
      });
      setScanResult(res);
      setIdentifier("");
      await loadAssignedEvents();
    } catch (err) {
      if (err instanceof ApiClientError && err.status >= 400 && err.status < 500) {
        const ticketDetail = (err.details.ticket as TicketScanInfo | undefined) ?? null;
        const checkInDetail = (err.details.check_in as CheckInBrief | undefined) ?? null;
        setScanResult({
          result: err.code,
          message: err.message,
          ticket: ticketDetail,
          check_in: checkInDetail,
        });
        setIdentifier("");
      } else {
        // Keep network / 5xx failures cleanly separated from authoritative ticket outcomes
        setNetworkError(extractFieldErrors(err));
      }
    } finally {
      setValidating(false);
      setTimeout(() => {
        identifierInputRef.current?.focus();
      }, 0);
    }
  };

  const isSuccess = scanResult?.result === "VALID";
  const resultBadge = scanResult ? statusToBadge(scanResult.result) : null;

  return (
    <AppShell headerTitle="Validate Ticket">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">
          Scan & Validate Ticket
        </h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          Enter or scan a ticket QR token or ticket number (`TH-...`). Entry is strictly single-use.
        </p>
      </div>

      {loadError ? <Alert message={loadError} /> : null}
      {networkError ? (
        <Alert
          message={`Request could not be verified: ${networkError}`}
          onDismiss={() => setNetworkError("")}
        />
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-lg items-start">
        <section className="lg:col-span-2 bg-surface border border-outline rounded p-xl flex flex-col gap-lg">
          {loadingEvents ? (
            <Spinner label="Loading assigned events..." />
          ) : (
            <form onSubmit={handleValidate} className="flex flex-col gap-md">
              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md">
                  Event Scope (optional — helps catch wrong-event tickets)
                </span>
                <select
                  id="scanner-event-scope"
                  name="event_id"
                  aria-label="Event scope"
                  value={selectedEventId}
                  onChange={(e) => setSelectedEventId(e.target.value)}
                  className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
                >
                  <option value="">Any Assigned Event</option>
                  {events.map((ev) => (
                    <option key={ev.id} value={ev.id}>
                      {ev.title} ({ev.checked_in_count}/{ev.total_tickets_sold} checked in)
                    </option>
                  ))}
                </select>
              </label>

              <label className="flex flex-col gap-xs">
                <span className="font-label text-label-md">
                  QR Token or Ticket Number
                </span>
                <input
                  id="ticket-identifier"
                  name="ticket_identifier"
                  ref={identifierInputRef}
                  type="text"
                  required
                  autoFocus
                  autoComplete="off"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  placeholder="Paste QR token or enter TH-..."
                  className="min-h-touch-target px-md py-sm rounded border border-outline bg-background font-mono text-body-md"
                />
              </label>

              <div>
                <Button type="submit" loading={validating} icon="qr_code_scanner">
                  Validate & Check In
                </Button>
              </div>
            </form>
          )}

          {scanResult && resultBadge ? (
            <div
              role="status"
              className={`rounded border p-lg flex flex-col gap-md ${
                isSuccess
                  ? "bg-success-container border-success text-on-success-container"
                  : "bg-error-container border-error text-on-error-container"
              }`}
            >
              <div className="flex items-center justify-between gap-sm">
                <div className="flex items-center gap-sm">
                  <span className="material-symbols-outlined text-[28px]" aria-hidden="true">
                    {isSuccess ? "verified" : "gpp_maybe"}
                  </span>
                  <div>
                    <h2 className="font-headline text-title-lg">{scanResult.result}</h2>
                    <p className="font-body text-body-md">{scanResult.message}</p>
                  </div>
                </div>
                <Badge variant={resultBadge.variant} icon={resultBadge.icon}>
                  {scanResult.result}
                </Badge>
              </div>

              {scanResult.ticket ? (
                <div className="rounded bg-surface/90 text-on-surface border border-outline p-md grid grid-cols-1 sm:grid-cols-2 gap-sm text-body-sm">
                  <div>
                    <span className="text-on-surface-variant">Ticket #: </span>
                    <span className="font-mono font-semibold">
                      {scanResult.ticket.ticket_number}
                    </span>
                  </div>
                  <div>
                    <span className="text-on-surface-variant">Tier: </span>
                    <span className="font-semibold">{scanResult.ticket.ticket_type}</span>
                  </div>
                  <div>
                    <span className="text-on-surface-variant">Event: </span>
                    <span>{scanResult.ticket.event_name}</span>
                  </div>
                  <div>
                    <span className="text-on-surface-variant">Venue: </span>
                    <span>{scanResult.ticket.event_venue}</span>
                  </div>
                </div>
              ) : null}

              {scanResult.check_in ? (
                <div className="rounded bg-surface/90 text-on-surface border border-outline p-md text-body-sm">
                  <p>
                    <strong>Check-in time:</strong>{" "}
                    {formatDateTime(scanResult.check_in.checked_in_at)}
                  </p>
                  <p>
                    <strong>Checked in by:</strong> {scanResult.check_in.scanner_name} (
                    {scanResult.check_in.scanner_email})
                  </p>
                </div>
              ) : null}
            </div>
          ) : null}
        </section>

        <aside className="bg-surface border border-outline rounded p-lg flex flex-col gap-md">
          <h2 className="font-title text-title-lg text-on-surface">
            Assigned Events
          </h2>
          {events.length === 0 ? (
            <p className="font-body text-body-sm text-on-surface-variant">
              No events assigned to your scanner account yet.
            </p>
          ) : (
            <ul className="flex flex-col gap-sm">
              {events.map((ev) => (
                <li
                  key={ev.id}
                  className="p-sm rounded border border-outline bg-background flex flex-col gap-xs"
                >
                  <p className="font-title text-title-md text-on-surface">{ev.title}</p>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    {ev.venue}
                  </p>
                  <p className="font-mono text-body-sm text-primary tabular-nums">
                    {ev.checked_in_count} / {ev.total_tickets_sold} checked in
                  </p>
                </li>
              ))}
            </ul>
          )}
        </aside>
      </div>
    </AppShell>
  );
}
