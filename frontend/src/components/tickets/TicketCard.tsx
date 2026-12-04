import { useEffect, useState } from "react";
import { apiFetchBlob, extractFieldErrors } from "../../lib/apiClient";
import { formatDateTime } from "../../lib/format";
import type { Ticket } from "../../types/api";
import { Alert } from "../ui/Alert";
import { Badge, statusToBadge } from "../ui/Badge";
import { Button } from "../ui/Button";

export function TicketCard({ ticket }: { ticket: Ticket }) {
  const [qrUrl, setQrUrl] = useState<string | null>(null);
  const [showQr, setShowQr] = useState(false);
  const [loadingQr, setLoadingQr] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (qrUrl) {
        URL.revokeObjectURL(qrUrl);
      }
    };
  }, [qrUrl]);

  const handleToggleQr = async () => {
    if (showQr) {
      setShowQr(false);
      return;
    }
    if (qrUrl) {
      setShowQr(true);
      return;
    }
    setLoadingQr(true);
    setError(null);
    try {
      const blob = await apiFetchBlob(`/tickets/${ticket.id}/qr/`);
      const objectUrl = URL.createObjectURL(blob);
      setQrUrl(objectUrl);
      setShowQr(true);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoadingQr(false);
    }
  };

  const handleDownloadPdf = async () => {
    setDownloading(true);
    setError(null);
    try {
      const blob = await apiFetchBlob(`/tickets/${ticket.id}/download/`);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `ticket-${ticket.ticket_number}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setDownloading(false);
    }
  };

  const badge = statusToBadge(ticket.status);

  return (
    <article className="bg-surface border border-outline rounded p-lg flex flex-col gap-md">
      <div className="flex flex-wrap items-start justify-between gap-sm">
        <div>
          <p className="font-mono text-mono-md text-primary">{ticket.ticket_number}</p>
          <h3 className="font-title text-title-md text-on-surface">{ticket.event_title}</h3>
          <p className="font-body text-body-sm text-on-surface-variant">
            {ticket.ticket_type_name} · Ref: {ticket.booking_reference}
          </p>
        </div>
        <Badge variant={badge.variant} icon={badge.icon}>
          {ticket.status}
        </Badge>
      </div>

      <div className="text-body-sm text-on-surface-variant flex flex-col gap-xs">
        <span>Venue: {ticket.event_venue}</span>
        <span>Starts: {formatDateTime(ticket.event_starts_at)}</span>
      </div>

      {error ? <Alert message={error} onDismiss={() => setError(null)} /> : null}

      {showQr && qrUrl ? (
        <div className="p-md bg-surface-variant border border-outline rounded flex flex-col items-center gap-xs">
          <img
            src={qrUrl}
            alt={`QR code for ${ticket.ticket_number}`}
            className="w-[160px] h-[160px] bg-surface p-xs rounded border border-outline"
          />
          <span className="font-mono text-body-sm text-on-surface-variant break-all text-center">
            {ticket.qr_token}
          </span>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-sm pt-xs">
        <Button
          variant="secondary"
          onClick={() => void handleToggleQr()}
          disabled={loadingQr}
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            qr_code_2
          </span>
          {loadingQr ? "Loading QR..." : showQr ? "Hide QR" : "Show QR"}
        </Button>
        <Button
          variant="primary"
          onClick={() => void handleDownloadPdf()}
          disabled={downloading}
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            download
          </span>
          {downloading ? "Downloading..." : "Download PDF"}
        </Button>
      </div>
    </article>
  );
}
