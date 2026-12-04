import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { KpiCard } from "../../components/ui/KpiCard";
import { Spinner } from "../../components/ui/Spinner";
import { useAuth } from "../../contexts/AuthContext";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatMoney } from "../../lib/format";
import type { OrganizerDashboardData } from "../../types/api";

export function OrganizerDashboardPage() {
  const { user, refreshUser } = useAuth();
  const [data, setData] = useState<OrganizerDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      if (!user) return;
      if (user.organizer_status !== "APPROVED") {
        setLoading(false);
        return;
      }
      setLoading(true);
      setError("");
      try {
        const res = await apiRequest<OrganizerDashboardData>("/dashboard/");
        if (active) setData(res);
      } catch (err) {
        if (active) setError(extractFieldErrors(err));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [user]);

  const orgStatus = user?.organizer_status ?? "PENDING";
  const badge = statusToBadge(orgStatus);

  return (
    <AppShell headerTitle={user?.organizer_profile?.organization_name ?? "Organizer Portal"}>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
        <div>
          <h1 className="font-headline text-headline-md text-on-surface">
            Organizer Dashboard
          </h1>
          <p className="font-body text-body-md text-on-surface-variant mt-xs">
            Event performance, ticket sales channels, and settlement summary.
          </p>
        </div>
        <div className="flex items-center gap-sm">
          <Badge variant={badge.variant} icon={badge.icon}>
            {orgStatus}
          </Badge>
          {orgStatus === "APPROVED" ? (
            <Link to="/organizer/events">
              <Button icon="add">Manage Events</Button>
            </Link>
          ) : null}
        </div>
      </div>

      {orgStatus !== "APPROVED" ? (
        <section className="bg-surface border border-outline rounded p-xl flex flex-col gap-md">
          <div className="flex items-start gap-md">
            <span
              className={`material-symbols-outlined text-[28px] ${
                orgStatus === "REJECTED" ? "text-error" : "text-warning"
              }`}
              aria-hidden="true"
            >
              {orgStatus === "REJECTED" ? "gpp_bad" : "hourglass_top"}
            </span>
            <div className="flex-1">
              <h2 className="font-title text-title-lg text-on-surface">
                {orgStatus === "REJECTED"
                  ? "Organizer Application Rejected"
                  : "Organizer Approval Pending"}
              </h2>
              <p className="font-body text-body-md text-on-surface-variant mt-xs">
                {orgStatus === "REJECTED"
                  ? "An administrator reviewed and rejected this organizer account. Creating events, staff accounts, and payouts is disabled."
                  : "Your organizer registration is awaiting administrator approval. Once approved, you can create events, configure POS/Scanner staff, and request payouts."}
              </p>
              {orgStatus === "REJECTED" && user?.organizer_profile?.rejection_note ? (
                <div className="mt-md p-md rounded bg-error-container text-on-error-container font-body text-body-sm">
                  <strong>Rejection note:</strong> {user.organizer_profile.rejection_note}
                </div>
              ) : null}
            </div>
          </div>
          <div>
            <Button variant="secondary" icon="refresh" onClick={() => void refreshUser()}>
              Refresh Approval Status
            </Button>
          </div>
        </section>
      ) : loading ? (
        <Spinner label="Loading organizer dashboard..." />
      ) : error ? (
        <Alert message={error} />
      ) : data ? (
        <>
          <section className="grid grid-cols-1 md:grid-cols-3 gap-lg">
            <KpiCard
              label="Available Balance"
              value={formatMoney(data.available_balance)}
              sublabel="Ready for payout withdrawal"
              highlighted
            />
            <KpiCard
              label="Net Payable Income"
              value={formatMoney(data.net_payable_income)}
              sublabel={`Gross ${formatMoney(data.gross_revenue)} − Fees ${formatMoney(
                data.platform_fees,
              )}`}
            />
            <KpiCard
              label="Total Tickets Sold"
              value={String(data.total_tickets_sold)}
              sublabel={`${data.total_events} total event(s)`}
            />
          </section>

          <section className="grid grid-cols-1 lg:grid-cols-2 gap-lg">
            <div className="bg-surface border border-outline rounded p-lg flex flex-col gap-md">
              <h2 className="font-title text-title-lg text-on-surface">
                Sales by Channel
              </h2>
              <div className="grid grid-cols-2 gap-md">
                <div className="p-md rounded bg-background border border-outline">
                  <p className="font-label text-label-md text-on-surface-variant">
                    Online Bookings
                  </p>
                  <p className="font-mono text-title-lg font-semibold text-on-surface tabular-nums mt-xs">
                    {formatMoney(data.online_revenue)}
                  </p>
                  <p className="font-body text-body-sm text-on-surface-variant mt-xs tabular-nums">
                    {data.online_sales} order(s) • {data.online_tickets_sold} ticket(s)
                  </p>
                </div>
                <div className="p-md rounded bg-background border border-outline">
                  <p className="font-label text-label-md text-on-surface-variant">
                    Point of Sale (Cash)
                  </p>
                  <p className="font-mono text-title-lg font-semibold text-on-surface tabular-nums mt-xs">
                    {formatMoney(data.pos_revenue)}
                  </p>
                  <p className="font-body text-body-sm text-on-surface-variant mt-xs tabular-nums">
                    {data.pos_sales} sale(s) • {data.pos_tickets_sold} ticket(s)
                  </p>
                </div>
              </div>
            </div>

            <div className="bg-surface border border-outline rounded p-lg flex flex-col gap-md">
              <h2 className="font-title text-title-lg text-on-surface">
                Payouts & Settlement
              </h2>
              <div className="grid grid-cols-2 gap-md">
                <div className="p-md rounded bg-background border border-outline">
                  <p className="font-label text-label-md text-on-surface-variant">
                    Pending Requests
                  </p>
                  <p className="font-mono text-title-lg font-semibold text-warning tabular-nums mt-xs">
                    {formatMoney(data.pending_payout_amount)}
                  </p>
                  <p className="font-body text-body-sm text-on-surface-variant mt-xs tabular-nums">
                    {data.pending_payout_requests} request(s) awaiting admin
                  </p>
                </div>
                <div className="p-md rounded bg-background border border-outline">
                  <p className="font-label text-label-md text-on-surface-variant">
                    Approved Payouts
                  </p>
                  <p className="font-mono text-title-lg font-semibold text-success tabular-nums mt-xs">
                    {formatMoney(data.approved_payouts)}
                  </p>
                  <p className="font-body text-body-sm text-on-surface-variant mt-xs tabular-nums">
                    {data.approved_payout_count} completed payout(s)
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap gap-sm pt-xs">
                <Link to="/organizer/payouts">
                  <Button variant="secondary" icon="payments">
                    Go to Payouts
                  </Button>
                </Link>
                <Link to="/organizer/pos-accounts">
                  <Button variant="ghost" icon="point_of_sale">
                    POS Accounts
                  </Button>
                </Link>
                <Link to="/organizer/scanner-accounts">
                  <Button variant="ghost" icon="qr_code_scanner">
                    Scanner Accounts
                  </Button>
                </Link>
              </div>
            </div>
          </section>
        </>
      ) : null}
    </AppShell>
  );
}
