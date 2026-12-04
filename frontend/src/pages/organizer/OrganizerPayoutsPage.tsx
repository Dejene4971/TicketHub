import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { KpiCard } from "../../components/ui/KpiCard";
import { Modal } from "../../components/ui/Modal";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { useAuth } from "../../contexts/AuthContext";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateShort, formatMoney, toCents } from "../../lib/format";
import type {
  BalanceSummary,
  FinancialTransaction,
  PaginatedResponse,
  PayoutAccount,
  PayoutAccountType,
  PayoutRequest,
} from "../../types/api";

export function OrganizerPayoutsPage() {
  const { user } = useAuth();
  const isApproved = user?.organizer_status === "APPROVED";

  const [balance, setBalance] = useState<BalanceSummary | null>(null);
  const [accounts, setAccounts] = useState<PayoutAccount[]>([]);
  const [payouts, setPayouts] = useState<PayoutRequest[]>([]);
  const [payoutsCount, setPayoutsCount] = useState(0);
  const [payoutsPage, setPayoutsPage] = useState(1);

  const [transactions, setTransactions] = useState<FinancialTransaction[]>([]);
  const [txCount, setTxCount] = useState(0);
  const [txPage, setTxPage] = useState(1);
  const [txType, setTxType] = useState("");
  const [txChannel, setTxChannel] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Add/Edit Payout Account modal
  const [accountModalOpen, setAccountModalOpen] = useState(false);
  const [editingAccount, setEditingAccount] = useState<PayoutAccount | null>(null);
  const [accountType, setAccountType] = useState<PayoutAccountType>("BANK");
  const [bankName, setBankName] = useState("");
  const [accountName, setAccountName] = useState("");
  const [accountNumber, setAccountNumber] = useState("");
  const [savingAccount, setSavingAccount] = useState(false);
  const [accountFormError, setAccountFormError] = useState("");

  // Request Payout modal
  const [payoutModalOpen, setPayoutModalOpen] = useState(false);
  const [selectedAccountId, setSelectedAccountId] = useState<string>("");
  const [requestAmount, setRequestAmount] = useState("");
  const [payoutFormError, setPayoutFormError] = useState("");
  const [submittingPayout, setSubmittingPayout] = useState(false);

  const loadFinance = useCallback(async () => {
    if (!isApproved) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [balRes, accRes, payRes, txRes] = await Promise.all([
        apiRequest<BalanceSummary>("/organizer/balance/"),
        apiRequest<PaginatedResponse<PayoutAccount>>("/organizer/payout-accounts/"),
        apiRequest<PaginatedResponse<PayoutRequest>>("/organizer/payouts/", {
          params: { page: payoutsPage },
        }),
        apiRequest<PaginatedResponse<FinancialTransaction>>("/organizer/transactions/", {
          params: {
            page: txPage,
            type: txType || undefined,
            channel: txChannel || undefined,
          },
        }),
      ]);
      setBalance(balRes);
      setAccounts(accRes.results);
      setPayouts(payRes.results);
      setPayoutsCount(payRes.count);
      setTransactions(txRes.results);
      setTxCount(txRes.count);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [isApproved, payoutsPage, txPage, txType, txChannel]);

  useEffect(() => {
    void loadFinance();
  }, [loadFinance]);

  const openAddAccount = () => {
    setEditingAccount(null);
    setAccountType("BANK");
    setBankName("");
    setAccountName("");
    setAccountNumber("");
    setAccountFormError("");
    setAccountModalOpen(true);
  };

  const openEditAccount = (acc: PayoutAccount) => {
    setEditingAccount(acc);
    setAccountType(acc.account_type);
    setBankName(acc.bank_name);
    setAccountName(acc.account_name);
    setAccountNumber("");
    setAccountFormError("");
    setAccountModalOpen(true);
  };

  const handleSaveAccount = async (e: FormEvent) => {
    e.preventDefault();
    setAccountFormError("");
    setSavingAccount(true);
    try {
      if (editingAccount) {
        const body: Record<string, string> = {
          account_type: accountType,
          bank_name: bankName.trim(),
          account_name: accountName.trim(),
        };
        if (accountNumber.trim()) {
          body.account_number = accountNumber.trim();
        }
        await apiRequest(`/organizer/payout-accounts/${editingAccount.id}/`, {
          method: "PATCH",
          body,
        });
        setSuccessMsg("Payout account updated.");
      } else {
        await apiRequest("/organizer/payout-accounts/", {
          method: "POST",
          body: {
            account_type: accountType,
            bank_name: bankName.trim(),
            account_name: accountName.trim(),
            account_number: accountNumber.trim(),
            is_active: true,
          },
        });
        setSuccessMsg("Payout account added.");
      }
      setAccountModalOpen(false);
      await loadFinance();
    } catch (err) {
      setAccountFormError(extractFieldErrors(err));
    } finally {
      setSavingAccount(false);
    }
  };

  const handleDeleteAccount = async (accId: number) => {
    setError("");
    setSuccessMsg("");
    try {
      await apiRequest(`/organizer/payout-accounts/${accId}/`, { method: "DELETE" });
      setSuccessMsg("Payout account deleted.");
      await loadFinance();
    } catch (err) {
      setError(extractFieldErrors(err));
    }
  };

  const activeAccounts = accounts.filter((a) => a.is_active);
  const availableCents = balance ? (toCents(balance.available_balance) ?? 0n) : 0n;

  const openRequestPayout = () => {
    setPayoutFormError("");
    setRequestAmount("");
    setSelectedAccountId(activeAccounts[0] ? String(activeAccounts[0].id) : "");
    setPayoutModalOpen(true);
  };

  const handleRequestPayout = async (e: FormEvent) => {
    e.preventDefault();
    setPayoutFormError("");
    const requestedCents = toCents(requestAmount);
    if (!selectedAccountId) {
      setPayoutFormError("Select a payout account first.");
      return;
    }
    if (requestedCents === null || requestedCents <= 0n) {
      setPayoutFormError("Enter a payout amount greater than ETB 0.00.");
      return;
    }
    if (balance && requestedCents > availableCents) {
      setPayoutFormError(
        `Amount exceeds your available balance (${formatMoney(balance.available_balance)}).`,
      );
      return;
    }

    const whole = requestedCents / 100n;
    const frac = (requestedCents % 100n).toString().padStart(2, "0");

    setSubmittingPayout(true);
    try {
      await apiRequest<PayoutRequest>("/organizer/payouts/", {
        method: "POST",
        body: {
          payout_account_id: Number(selectedAccountId),
          amount: `${whole}.${frac}`,
        },
      });
      setPayoutModalOpen(false);
      setSuccessMsg("Payout request submitted for admin review.");
      setPayoutsPage(1);
      await loadFinance();
    } catch (err) {
      setPayoutFormError(extractFieldErrors(err));
    } finally {
      setSubmittingPayout(false);
    }
  };

  return (
    <AppShell headerTitle="Organizer Payouts & Ledger">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
        <div>
          <h1 className="font-headline text-headline-md text-on-surface">
            Payouts & Financial Ledger
          </h1>
          <p className="font-body text-body-md text-on-surface-variant mt-xs">
            Track gross sales, platform fees, withdrawable balance, and payout disbursements.
          </p>
        </div>
        {isApproved ? (
          <Button
            icon="payments"
            onClick={openRequestPayout}
            disabled={activeAccounts.length === 0 || availableCents <= 0n}
          >
            Request Payout
          </Button>
        ) : null}
      </div>

      {!isApproved ? (
        <Alert
          variant="warning"
          message="Your organizer account must be approved by an admin before managing payouts."
        />
      ) : loading ? (
        <Spinner label="Loading financial data..." />
      ) : (
        <>
          {error ? <Alert message={error} onDismiss={() => setError("")} /> : null}
          {successMsg ? (
            <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg("")} />
          ) : null}

          {balance ? (
            <>
              {/* Stitch KPI Summary Cards */}
              <section className="grid grid-cols-1 md:grid-cols-3 gap-lg">
                <KpiCard
                  label="Available Balance"
                  value={formatMoney(balance.available_balance)}
                  sublabel={`Net ${formatMoney(balance.net_income)} − Payouts`}
                  highlighted
                />
                <KpiCard
                  label="Pending Payouts"
                  value={formatMoney(balance.pending_payouts)}
                  sublabel="Awaiting admin approval"
                />
                <KpiCard
                  label="Approved Payouts"
                  value={formatMoney(balance.approved_payouts)}
                  sublabel={`Gross ${formatMoney(balance.gross_revenue)} (Fee ${formatMoney(
                    balance.platform_fees,
                  )})`}
                />
              </section>
            </>
          ) : null}

          {/* Payout Accounts Section */}
          <section className="bg-surface border border-outline rounded p-lg flex flex-col gap-md">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
              <div>
                <h2 className="font-title text-title-lg text-on-surface">Payout Accounts</h2>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Bank or mobile money destinations for approved payouts.
                </p>
              </div>
              <Button variant="secondary" icon="add" onClick={openAddAccount}>
                Add Account
              </Button>
            </div>

            {accounts.length === 0 ? (
              <EmptyState
                icon="account_balance"
                title="No payout accounts"
                description="Add a bank or mobile money account to request a payout withdrawal."
                action={
                  <Button variant="secondary" icon="add" onClick={openAddAccount}>
                    Add Account
                  </Button>
                }
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-md">
                {accounts.map((acc) => (
                  <div
                    key={acc.id}
                    className="border border-outline rounded p-md bg-background flex items-start justify-between gap-md"
                  >
                    <div className="flex items-start gap-sm">
                      <span
                        className="material-symbols-outlined text-[24px] text-primary mt-xs"
                        aria-hidden="true"
                      >
                        {acc.account_type === "MOBILE_MONEY"
                          ? "smartphone"
                          : "account_balance"}
                      </span>
                      <div>
                        <p className="font-title text-title-md text-on-surface">
                          {acc.bank_name}
                        </p>
                        <p className="font-body text-body-sm text-on-surface-variant">
                          {acc.account_name}
                        </p>
                        <p className="font-mono text-body-sm text-on-surface mt-xs">
                          {acc.masked_account_number} •{" "}
                          {acc.account_type === "MOBILE_MONEY" ? "Mobile Money" : "Bank"}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-xs">
                      <Button
                        variant="ghost"
                        icon="edit"
                        onClick={() => openEditAccount(acc)}
                      >
                        Edit
                      </Button>
                      <Button
                        variant="ghost"
                        icon="delete"
                        onClick={() => void handleDeleteAccount(acc.id)}
                      >
                        Delete
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Payout History Table */}
          <section className="bg-surface border border-outline rounded overflow-hidden">
            <div className="p-lg border-b border-outline">
              <h2 className="font-title text-title-lg text-on-surface">Payout History</h2>
            </div>
            {payouts.length === 0 ? (
              <div className="p-lg font-body text-body-md text-on-surface-variant">
                No payout requests submitted yet.
              </div>
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-outline bg-background">
                        <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                          Date
                        </th>
                        <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                          Destination Account
                        </th>
                        <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                          Amount
                        </th>
                        <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                          Status
                        </th>
                        <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                          Admin Notes
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-outline">
                      {payouts.map((p) => {
                        const badge = statusToBadge(p.status);
                        return (
                          <tr key={p.id}>
                            <td className="py-md px-lg font-body text-body-sm text-on-surface">
                              {formatDateShort(p.requested_at)}
                            </td>
                            <td className="py-md px-lg font-body text-body-sm text-on-surface">
                              {p.payout_account_summary.bank_name} (
                              {p.payout_account_summary.masked_account_number})
                            </td>
                            <td className="py-md px-lg font-mono text-body-md font-semibold tabular-nums">
                              {formatMoney(p.amount)}
                            </td>
                            <td className="py-md px-lg">
                              <Badge variant={badge.variant} icon={badge.icon}>
                                {p.status}
                              </Badge>
                            </td>
                            <td className="py-md px-lg font-body text-body-sm text-on-surface-variant">
                              {p.admin_notes || "—"}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <Pagination count={payoutsCount} page={payoutsPage} onPageChange={setPayoutsPage} />
              </>
            )}
          </section>

          {/* Financial Transactions Ledger */}
          <section className="bg-surface border border-outline rounded overflow-hidden">
            <div className="p-lg border-b border-outline flex flex-col sm:flex-row sm:items-center justify-between gap-md">
              <div>
                <h2 className="font-title text-title-lg text-on-surface">Financial Ledger</h2>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Append-only entries for ticket sales, platform fees, and payouts.
                </p>
              </div>
              <div className="flex gap-sm">
                <select
                  aria-label="Filter transaction type"
                  value={txType}
                  onChange={(e) => {
                    setTxType(e.target.value);
                    setTxPage(1);
                  }}
                  className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-sm"
                >
                  <option value="">All Types</option>
                  <option value="SALE">Sale</option>
                  <option value="PLATFORM_FEE">Platform Fee</option>
                  <option value="PAYOUT">Payout</option>
                </select>
                <select
                  aria-label="Filter channel"
                  value={txChannel}
                  onChange={(e) => {
                    setTxChannel(e.target.value);
                    setTxPage(1);
                  }}
                  className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-sm"
                >
                  <option value="">All Channels</option>
                  <option value="ONLINE">Online</option>
                  <option value="POS">POS</option>
                </select>
              </div>
            </div>

            {transactions.length === 0 ? (
              <div className="p-lg font-body text-body-md text-on-surface-variant">
                No ledger transactions matching filters.
              </div>
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-outline bg-background">
                        <th className="py-sm px-lg font-label text-label-md text-on-surface-variant">
                          Date
                        </th>
                        <th className="py-sm px-lg font-label text-label-md text-on-surface-variant">
                          Type
                        </th>
                        <th className="py-sm px-lg font-label text-label-md text-on-surface-variant">
                          Channel
                        </th>
                        <th className="py-sm px-lg font-label text-label-md text-on-surface-variant">
                          Reference
                        </th>
                        <th className="py-sm px-lg font-label text-label-md text-on-surface-variant text-right">
                          Amount
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-outline">
                      {transactions.map((tx) => (
                        <tr key={tx.id}>
                          <td className="py-sm px-lg font-body text-body-sm">
                            {formatDateShort(tx.created_at)}
                          </td>
                          <td className="py-sm px-lg">
                            <Badge variant={tx.type === "SALE" ? "success" : "neutral"}>
                              {tx.type}
                            </Badge>
                          </td>
                          <td className="py-sm px-lg font-body text-body-sm text-on-surface-variant">
                            {tx.channel ?? "—"}
                          </td>
                          <td className="py-sm px-lg font-mono text-body-sm">
                            {tx.booking_reference || tx.event_title || "—"}
                          </td>
                          <td className="py-sm px-lg text-right font-mono font-semibold tabular-nums">
                            {formatMoney(tx.amount)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pagination count={txCount} page={txPage} onPageChange={setTxPage} />
              </>
            )}
          </section>
        </>
      )}

      {/* Add/Edit Payout Account Modal */}
      <Modal
        open={accountModalOpen}
        title={editingAccount ? "Edit Payout Account" : "Add Payout Account"}
        onClose={() => setAccountModalOpen(false)}
      >
        <form onSubmit={handleSaveAccount} className="flex flex-col gap-md">
          {accountFormError ? <Alert message={accountFormError} /> : null}
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Account Type</span>
            <select
              value={accountType}
              onChange={(e) => setAccountType(e.target.value as PayoutAccountType)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            >
              <option value="BANK">Bank Account</option>
              <option value="MOBILE_MONEY">Mobile Money (e.g. Telebirr)</option>
            </select>
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Bank / Provider Name</span>
            <input
              type="text"
              required
              value={bankName}
              onChange={(e) => setBankName(e.target.value)}
              placeholder="Commercial Bank of Ethiopia"
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Account Holder Name</span>
            <input
              type="text"
              required
              value={accountName}
              onChange={(e) => setAccountName(e.target.value)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">
              Account / Phone Number{" "}
              {editingAccount ? "(leave blank to keep existing)" : ""}
            </span>
            <input
              type="text"
              required={!editingAccount}
              value={accountNumber}
              onChange={(e) => setAccountNumber(e.target.value)}
              placeholder="1000123456789"
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md font-mono"
            />
          </label>
          <div className="flex justify-end gap-md pt-sm">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setAccountModalOpen(false)}
              disabled={savingAccount}
            >
              Cancel
            </Button>
            <Button type="submit" loading={savingAccount} icon="save">
              Save Account
            </Button>
          </div>
        </form>
      </Modal>

      {/* Request Payout Modal (Stitch code.html pattern) */}
      <Modal
        open={payoutModalOpen}
        title="Request Payout"
        onClose={() => setPayoutModalOpen(false)}
      >
        <form onSubmit={handleRequestPayout} className="flex flex-col gap-md">
          {balance ? (
            <div className="p-md rounded bg-background border border-outline flex items-center justify-between">
              <span className="font-label text-label-md text-on-surface-variant">
                Available Balance
              </span>
              <span className="font-mono text-title-lg font-semibold text-primary tabular-nums">
                {formatMoney(balance.available_balance)}
              </span>
            </div>
          ) : null}

          {payoutFormError ? <Alert message={payoutFormError} /> : null}

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Payout Account</span>
            <select
              value={selectedAccountId}
              onChange={(e) => setSelectedAccountId(e.target.value)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            >
              {activeAccounts.map((acc) => (
                <option key={acc.id} value={acc.id}>
                  {acc.bank_name} ({acc.masked_account_number})
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Amount (ETB)</span>
            <input
              type="number"
              step="0.01"
              min="0.01"
              required
              value={requestAmount}
              onChange={(e) => {
                setRequestAmount(e.target.value);
                if (payoutFormError) setPayoutFormError("");
              }}
              placeholder="0.00"
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md font-mono"
            />
          </label>

          <div className="flex justify-end gap-md pt-sm">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setPayoutModalOpen(false)}
              disabled={submittingPayout}
            >
              Cancel
            </Button>
            <Button type="submit" loading={submittingPayout} icon="send">
              Submit Request
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
