import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { TicketCard } from "../../components/tickets/TicketCard";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import type { PaginatedResponse, Ticket, TicketStatus } from "../../types/api";

export function MyTicketsPage() {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<TicketStatus | "">("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    void (async () => {
      try {
        const res = await apiRequest<PaginatedResponse<Ticket>>("/tickets/", {
          params: {
            page,
            status: statusFilter || undefined,
          },
        });
        if (active) {
          setTickets(res.results);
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
    <AppShell headerTitle="My Electronic Tickets">
      <div className="flex flex-wrap items-center justify-between gap-md">
        <h1 className="font-headline text-headline-lg text-on-surface">My Tickets</h1>
        <select
          aria-label="Filter by ticket status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as TicketStatus | "");
            setPage(1);
          }}
          className="min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-md text-on-surface"
        >
          <option value="">All statuses</option>
          <option value="VALID">Valid</option>
          <option value="USED">Used</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </div>

      {error ? <Alert message={error} onDismiss={() => setError(null)} /> : null}

      {loading ? (
        <Spinner />
      ) : tickets.length === 0 ? (
        <EmptyState
          icon="confirmation_number"
          title="No electronic tickets yet"
          description="Confirm a booking to receive your QR tickets."
          action={
            <Link to="/events">
              <Button variant="primary">Browse events</Button>
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-lg">
            {tickets.map((ticket) => (
              <TicketCard key={ticket.id} ticket={ticket} />
            ))}
          </div>
          <Pagination count={count} page={page} onPageChange={setPage} />
        </>
      )}
    </AppShell>
  );
}
