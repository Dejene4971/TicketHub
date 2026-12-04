import { useCallback, useEffect, useState } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateShort, formatMoney } from "../../lib/format";
import type { BookingDetail, PaginatedResponse } from "../../types/api";

export function POSSalesHistoryPage() {
  const [sales, setSales] = useState<BookingDetail[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadSales = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<PaginatedResponse<BookingDetail>>("/pos/sales/", {
        params: {
          page,
          search: search.trim() || undefined,
        },
      });
      setSales(res.results);
      setCount(res.count);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [page, search]);

  useEffect(() => {
    void loadSales();
  }, [loadSales]);

  return (
    <AppShell headerTitle="POS Sales History">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">
          Cash Sales History
        </h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          All confirmed point-of-sale transactions processed by your terminal.
        </p>
      </div>

      <section className="bg-surface border border-outline rounded p-md">
        <input
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          placeholder="Search reference or event title..."
          className="w-full min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        />
      </section>

      {error ? <Alert message={error} /> : null}

      {loading ? (
        <Spinner label="Loading POS sales..." />
      ) : sales.length === 0 ? (
        <EmptyState
          icon="receipt_long"
          title="No POS sales recorded"
          description="Cash sales processed at the Sell Tickets terminal will appear here."
        />
      ) : (
        <section className="bg-surface border border-outline rounded overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-outline bg-background">
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Reference
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Event
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Tickets
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Date
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Status
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                    Cash Total
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline">
                {sales.map((sale) => {
                  const badge = statusToBadge(sale.status);
                  return (
                    <tr key={sale.id}>
                      <td className="py-md px-lg font-mono text-body-sm text-on-surface">
                        {sale.reference}
                      </td>
                      <td className="py-md px-lg font-title text-title-md">
                        {sale.event_title}
                      </td>
                      <td className="py-md px-lg font-body text-body-sm text-on-surface-variant">
                        {sale.tickets?.length ??
                          sale.items.reduce((s, i) => s + i.quantity, 0)}{" "}
                        ticket(s)
                      </td>
                      <td className="py-md px-lg font-body text-body-sm text-on-surface-variant">
                        {formatDateShort(sale.created_at)}
                      </td>
                      <td className="py-md px-lg">
                        <Badge variant={badge.variant} icon={badge.icon}>
                          {sale.status}
                        </Badge>
                      </td>
                      <td className="py-md px-lg text-right font-mono font-semibold tabular-nums">
                        {formatMoney(sale.total_amount)}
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
