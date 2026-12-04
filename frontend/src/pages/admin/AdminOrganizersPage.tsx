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
import type {
  BalanceSummary,
  OrganizerProfileDetail,
  PaginatedResponse,
} from "../../types/api";

export function AdminOrganizersPage() {
  const [organizers, setOrganizers] = useState<OrganizerProfileDetail[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Reject modal
  const [rejectTarget, setRejectTarget] = useState<OrganizerProfileDetail | null>(null);
  const [rejectNote, setRejectNote] = useState("");
  const [processingId, setProcessingId] = useState<number | null>(null);

  // Balance inspection modal
  const [balanceTarget, setBalanceTarget] = useState<OrganizerProfileDetail | null>(null);
  const [orgBalance, setOrgBalance] = useState<BalanceSummary | null>(null);
  const [loadingBalance, setLoadingBalance] = useState(false);

  const loadOrganizers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiRequest<PaginatedResponse<OrganizerProfileDetail>>(
        "/admin/organizers/",
        {
          params: {
            page,
            status: statusFilter || undefined,
            search: search.trim() || undefined,
          },
        },
      );
      setOrganizers(data.results);
      setCount(data.count);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, search]);

  useEffect(() => {
    void loadOrganizers();
  }, [loadOrganizers]);

  const handleApprove = async (org: OrganizerProfileDetail) => {
    setProcessingId(org.id);
    setError("");
    setSuccessMsg("");
    try {
      await apiRequest(`/admin/organizers/${org.id}/approve/`, { method: "POST" });
      setSuccessMsg(`${org.organization_name} approved.`);
      await loadOrganizers();
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setProcessingId(null);
    }
  };

  const handleReject = async (e: FormEvent) => {
    e.preventDefault();
    if (!rejectTarget) return;
    setProcessingId(rejectTarget.id);
    setError("");
    setSuccessMsg("");
    try {
      await apiRequest(`/admin/organizers/${rejectTarget.id}/reject/`, {
        method: "POST",
        body: { note: rejectNote.trim() },
      });
      setSuccessMsg(`${rejectTarget.organization_name} rejected.`);
      setRejectTarget(null);
      setRejectNote("");
      await loadOrganizers();
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setProcessingId(null);
    }
  };

  const openBalanceModal = async (org: OrganizerProfileDetail) => {
    setBalanceTarget(org);
    setOrgBalance(null);
    setLoadingBalance(true);
    try {
      const bal = await apiRequest<BalanceSummary>(`/admin/organizers/${org.id}/balance/`);
      setOrgBalance(bal);
    } catch (err) {
      setError(extractFieldErrors(err));
      setBalanceTarget(null);
    } finally {
      setLoadingBalance(false);
    }
  };

  return (
    <AppShell headerTitle="Organizer Approvals">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">Organizers</h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          Review organizer applications, approve or reject accounts, and inspect balances.
        </p>
      </div>

      <section className="bg-surface border border-outline rounded p-md flex flex-col sm:flex-row gap-md">
        <input
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          placeholder="Search organization or email..."
          className="flex-1 min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        />
        <select
          aria-label="Filter organizer status"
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
        <Spinner label="Loading organizers..." />
      ) : organizers.length === 0 ? (
        <EmptyState
          icon="verified_user"
          title="No organizers found"
          description="Try clearing your search or status filter."
        />
      ) : (
        <section className="bg-surface border border-outline rounded overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-outline bg-background">
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Organization
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Owner
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Applied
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
                {organizers.map((org) => {
                  const badge = statusToBadge(org.status);
                  return (
                    <tr key={org.id}>
                      <td className="py-md px-lg">
                        <p className="font-title text-title-md text-on-surface">
                          {org.organization_name}
                        </p>
                        <p className="font-body text-body-sm text-on-surface-variant">
                          {org.phone}
                        </p>
                      </td>
                      <td className="py-md px-lg">
                        <p className="font-body text-body-md text-on-surface">{org.full_name}</p>
                        <p className="font-mono text-body-sm text-on-surface-variant">
                          {org.email}
                        </p>
                      </td>
                      <td className="py-md px-lg font-body text-body-sm text-on-surface-variant">
                        {formatDateShort(org.created_at)}
                      </td>
                      <td className="py-md px-lg">
                        <Badge variant={badge.variant} icon={badge.icon}>
                          {org.status}
                        </Badge>
                      </td>
                      <td className="py-md px-lg text-right">
                        <div className="inline-flex flex-wrap justify-end gap-xs">
                          <Button
                            variant="ghost"
                            icon="account_balance_wallet"
                            onClick={() => void openBalanceModal(org)}
                          >
                            Balance
                          </Button>
                          {org.status !== "APPROVED" ? (
                            <Button
                              variant="secondary"
                              icon="check"
                              loading={processingId === org.id}
                              onClick={() => void handleApprove(org)}
                            >
                              Approve
                            </Button>
                          ) : null}
                          {org.status !== "REJECTED" ? (
                            <Button
                              variant="danger"
                              icon="close"
                              disabled={processingId === org.id}
                              onClick={() => {
                                setRejectTarget(org);
                                setRejectNote("");
                              }}
                            >
                              Reject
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
          <Pagination count={count} page={page} onPageChange={setPage} />
        </section>
      )}

      {/* Reject Modal */}
      <Modal
        open={Boolean(rejectTarget)}
        title={`Reject ${rejectTarget?.organization_name ?? ""}`}
        onClose={() => setRejectTarget(null)}
      >
        <form onSubmit={handleReject} className="flex flex-col gap-md">
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Rejection Reason / Note</span>
            <textarea
              rows={3}
              required
              value={rejectNote}
              onChange={(e) => setRejectNote(e.target.value)}
              placeholder="Explain what is missing or why the application was rejected..."
              className="px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <div className="flex justify-end gap-md">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setRejectTarget(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="danger"
              loading={processingId === rejectTarget?.id}
              icon="gpp_bad"
            >
              Confirm Reject
            </Button>
          </div>
        </form>
      </Modal>

      {/* Balance Modal */}
      <Modal
        open={Boolean(balanceTarget)}
        title={`Balance — ${balanceTarget?.organization_name ?? ""}`}
        onClose={() => setBalanceTarget(null)}
      >
        {loadingBalance ? (
          <Spinner label="Loading organizer balance..." />
        ) : orgBalance ? (
          <dl className="flex flex-col gap-sm text-body-md">
            <div className="flex justify-between">
              <dt className="text-on-surface-variant">Gross Revenue</dt>
              <dd className="font-mono tabular-nums">{formatMoney(orgBalance.gross_revenue)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-on-surface-variant">Platform Fees</dt>
              <dd className="font-mono tabular-nums">
                {formatMoney(orgBalance.platform_fees)}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-on-surface-variant">Net Income</dt>
              <dd className="font-mono tabular-nums">{formatMoney(orgBalance.net_income)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-on-surface-variant">Approved Payouts</dt>
              <dd className="font-mono tabular-nums">
                {formatMoney(orgBalance.approved_payouts)}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-on-surface-variant">Pending Payouts</dt>
              <dd className="font-mono tabular-nums">
                {formatMoney(orgBalance.pending_payouts)}
              </dd>
            </div>
            <div className="flex justify-between border-t border-outline pt-sm">
              <dt className="font-title text-title-md">Available Balance</dt>
              <dd className="font-mono font-semibold text-primary tabular-nums">
                {formatMoney(orgBalance.available_balance)}
              </dd>
            </div>
          </dl>
        ) : null}
      </Modal>
    </AppShell>
  );
}
