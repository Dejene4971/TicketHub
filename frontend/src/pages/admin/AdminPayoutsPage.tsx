import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Modal } from "../../components/ui/Modal";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateShort, formatMoney } from "../../lib/format";
import type { PaginatedResponse, PayoutRequest } from "../../types/api";

export function AdminPayoutsPage() {
  const [payouts, setPayouts] = useState<PayoutRequest[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const [decisionTarget, setDecisionTarget] = useState<{
    payout: PayoutRequest;
    action: "approve" | "reject";
  } | null>(null);
  const [adminNotes, setAdminNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadPayouts = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<PaginatedResponse<PayoutRequest>>("/admin/payouts/", {
        params: {
          page,
          status: statusFilter || undefined,
        },
      });
      setPayouts(res.results);
      setCount(res.count);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter]);

  useEffect(() => {
    void loadPayouts();
  }, [loadPayouts]);

  const handleDecision = async (e: FormEvent) => {
    e.preventDefault();
    if (!decisionTarget) return;
    setSubmitting(true);
    setError("");
    setSuccessMsg("");
    try {
      await apiRequest(
        `/admin/payouts/${decisionTarget.payout.id}/${decisionTarget.action}/`,
        {
          method: "POST",
          body: { admin_notes: adminNotes.trim() },
        },
      );
      setSuccessMsg(
        `Payout #${decisionTarget.payout.id} ${
          decisionTarget.action === "approve" ? "approved and logged" : "rejected"
        }.`,
      );
      setDecisionTarget(null);
      setAdminNotes("");
      await loadPayouts();
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell headerTitle="Payout Reviews">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">Payout Requests</h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          Approve or reject organizer payout withdrawals. Approvals post an immutable PAYOUT ledger entry.
        </p>
      </div>

      <section className="bg-surface border border-outline rounded p-md flex flex-col sm:flex-row gap-md">
        <select
          aria-label="Filter payout status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        >
          <option value="">All Statuses</option>
          <option value="PENDING">Pending</option>
          <option value="APPROVED">Approved</option>
          <option value="REJECTED">Rejected</option>
        </select>
      </section>

      {error ? <Alert message={error} onDismiss={() => setError("")} /> : null}
      {successMsg ? (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg("")} />
      ) : null}

      {loading ? (
        <Spinner label="Loading payout requests..." />
      ) : payouts.length === 0 ? (
        <EmptyState
          icon="payments"
          title="No payout requests"
          description="Organizer payout requests will appear here when submitted."
        />
      ) : (
        <section className="bg-surface border border-outline rounded overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-outline bg-background">
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Organizer
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Account
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Requested
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                    Amount
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Status
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline">
                {payouts.map((p) => {
                  const badge = statusToBadge(p.status);
                  return (
                    <tr key={p.id}>
                      <td className="py-md px-lg font-title text-title-md text-on-surface">
                        {p.organizer_name}
                      </td>
                      <td className="py-md px-lg font-body text-body-sm text-on-surface">
                        {p.payout_account_summary.bank_name} (
                        {p.payout_account_summary.masked_account_number})
                      </td>
                      <td className="py-md px-lg font-body text-body-sm text-on-surface-variant">
                        {formatDateShort(p.requested_at)}
                      </td>
                      <td className="py-md px-lg text-right font-mono font-semibold tabular-nums">
                        {formatMoney(p.amount)}
                      </td>
                      <td className="py-md px-lg">
                        <Badge variant={badge.variant} icon={badge.icon}>
                          {p.status}
                        </Badge>
                      </td>
                      <td className="py-md px-lg text-right">
                        {p.status === "PENDING" ? (
                          <div className="inline-flex gap-xs">
                            <Button
                              variant="secondary"
                              icon="check"
                              onClick={() => {
                                setDecisionTarget({ payout: p, action: "approve" });
                                setAdminNotes("");
                              }}
                            >
                              Approve
                            </Button>
                            <Button
                              variant="danger"
                              icon="close"
                              onClick={() => {
                                setDecisionTarget({ payout: p, action: "reject" });
                                setAdminNotes("");
                              }}
                            >
                              Reject
                            </Button>
                          </div>
                        ) : (
                          <span className="font-body text-body-sm text-on-surface-variant">
                            {p.admin_notes || p.reviewed_by_email || "Reviewed"}
                          </span>
                        )}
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

      <Modal
        open={Boolean(decisionTarget)}
        title={
          decisionTarget?.action === "approve"
            ? `Approve Payout — ${formatMoney(decisionTarget.payout.amount)}`
            : `Reject Payout — ${formatMoney(decisionTarget?.payout.amount ?? 0)}`
        }
        onClose={() => setDecisionTarget(null)}
      >
        <form onSubmit={handleDecision} className="flex flex-col gap-md">
          <p className="font-body text-body-md text-on-surface-variant">
            Organizer: <strong>{decisionTarget?.payout.organizer_name}</strong> •{" "}
            {decisionTarget?.payout.payout_account_summary.bank_name} (
            {decisionTarget?.payout.payout_account_summary.masked_account_number})
          </p>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Admin Notes (optional)</span>
            <textarea
              rows={3}
              value={adminNotes}
              onChange={(e) => setAdminNotes(e.target.value)}
              placeholder="Reference number or review notes..."
              className="px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <div className="flex justify-end gap-md">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setDecisionTarget(null)}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant={decisionTarget?.action === "reject" ? "danger" : "primary"}
              loading={submitting}
              icon={decisionTarget?.action === "reject" ? "close" : "check"}
            >
              {decisionTarget?.action === "approve" ? "Confirm Approve" : "Confirm Reject"}
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
