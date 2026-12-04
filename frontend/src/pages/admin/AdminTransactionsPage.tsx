import { useCallback, useEffect, useState } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateShort, formatMoney } from "../../lib/format";
import type { FinancialTransaction, PaginatedResponse } from "../../types/api";

export function AdminTransactionsPage() {
  const [transactions, setTransactions] = useState<FinancialTransaction[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [txType, setTxType] = useState("");
  const [channel, setChannel] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadTransactions = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<PaginatedResponse<FinancialTransaction>>(
        "/admin/transactions/",
        {
          params: {
            page,
            type: txType || undefined,
            channel: channel || undefined,
          },
        },
      );
      setTransactions(res.results);
      setCount(res.count);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [page, txType, channel]);

  useEffect(() => {
    void loadTransactions();
  }, [loadTransactions]);

  return (
    <AppShell headerTitle="Global Financial Ledger">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">
          Financial Ledger
        </h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          Immutable audit trail of all sales, platform fees, and approved payouts.
        </p>
      </div>

      <section className="bg-surface border border-outline rounded p-md flex flex-col sm:flex-row gap-md">
        <select
          aria-label="Filter transaction type"
          value={txType}
          onChange={(e) => {
            setTxType(e.target.value);
            setPage(1);
          }}
          className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        >
          <option value="">All Types</option>
          <option value="SALE">Sale</option>
          <option value="PLATFORM_FEE">Platform Fee</option>
          <option value="PAYOUT">Payout</option>
        </select>
        <select
          aria-label="Filter channel"
          value={channel}
          onChange={(e) => {
            setChannel(e.target.value);
            setPage(1);
          }}
          className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        >
          <option value="">All Channels</option>
          <option value="ONLINE">Online</option>
          <option value="POS">POS</option>
        </select>
      </section>

      {error ? <Alert message={error} /> : null}

      {loading ? (
        <Spinner label="Loading financial ledger..." />
      ) : transactions.length === 0 ? (
        <EmptyState
          icon="receipt_long"
          title="No transactions found"
          description="No ledger records match your filters."
        />
      ) : (
        <section className="bg-surface border border-outline rounded overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-outline bg-background">
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Date
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Organizer
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Type
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Channel
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Reference
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                    Amount
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline">
                {transactions.map((tx) => (
                  <tr key={tx.id}>
                    <td className="py-md px-lg font-body text-body-sm">
                      {formatDateShort(tx.created_at)}
                    </td>
                    <td className="py-md px-lg font-title text-title-md">
                      {tx.organizer_name}
                    </td>
                    <td className="py-md px-lg">
                      <Badge variant={tx.type === "SALE" ? "success" : "neutral"}>
                        {tx.type}
                      </Badge>
                    </td>
                    <td className="py-md px-lg font-body text-body-sm text-on-surface-variant">
                      {tx.channel ?? "—"}
                    </td>
                    <td className="py-md px-lg font-mono text-body-sm">
                      {tx.booking_reference || tx.event_title || "—"}
                    </td>
                    <td className="py-md px-lg text-right font-mono font-semibold tabular-nums">
                      {formatMoney(tx.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination count={count} page={page} onPageChange={setPage} />
        </section>
      )}
    </AppShell>
  );
}
