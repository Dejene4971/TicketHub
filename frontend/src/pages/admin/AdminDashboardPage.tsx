import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { KpiCard } from "../../components/ui/KpiCard";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatMoney } from "../../lib/format";
import type { AdminDashboardData } from "../../types/api";

export function AdminDashboardPage() {
  const [data, setData] = useState<AdminDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const res = await apiRequest<AdminDashboardData>("/dashboard/");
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
  }, []);

  return (
    <AppShell headerTitle="Platform Administration">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
        <div>
          <h1 className="font-headline text-headline-md text-on-surface">
            Admin Overview
          </h1>
          <p className="font-body text-body-md text-on-surface-variant mt-xs">
            Platform-wide revenue, organizer approvals, ticket volume, and payouts.
          </p>
        </div>
        <div className="flex gap-sm">
          <Link to="/admin/organizers">
            <Button variant="secondary" icon="verified_user">
              Review Organizers
            </Button>
          </Link>
          <Link to="/admin/payouts">
            <Button icon="payments">Review Payouts</Button>
          </Link>
        </div>
      </div>

      {loading ? (
        <Spinner label="Loading admin metrics..." />
      ) : error ? (
        <Alert message={error} />
      ) : data ? (
        <>
          <section className="grid grid-cols-1 md:grid-cols-3 gap-lg">
            <KpiCard
              label="Total Ticket Revenue"
              value={formatMoney(data.total_ticket_revenue)}
              sublabel={`Online ${formatMoney(data.online_revenue)} • POS ${formatMoney(
                data.pos_revenue,
              )}`}
              highlighted
            />
            <KpiCard
              label="Platform Fees Collected"
              value={formatMoney(data.total_platform_fees)}
              sublabel={`${data.total_tickets_sold} total tickets sold`}
            />
            <KpiCard
              label="Pending Payouts"
              value={formatMoney(data.pending_payout_amount)}
              sublabel={`${data.pending_payout_requests} request(s) awaiting action`}
            />
          </section>

          <section className="grid grid-cols-1 md:grid-cols-3 gap-lg">
            <KpiCard
              label="Organizers"
              value={`${data.approved_organizers} / ${data.total_organizers}`}
              sublabel={`${data.pending_organizers} pending approval`}
            />
            <KpiCard
              label="Total Events"
              value={String(data.total_events)}
              sublabel={`${data.total_online_sales} online • ${data.total_pos_sales} POS orders`}
            />
            <KpiCard
              label="Approved Payouts"
              value={formatMoney(data.approved_payout_amount)}
              sublabel={`${data.approved_payouts} approved • ${data.rejected_payouts} rejected`}
            />
          </section>
        </>
      ) : null}
    </AppShell>
  );
}
