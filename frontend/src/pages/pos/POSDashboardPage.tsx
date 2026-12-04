import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { KpiCard } from "../../components/ui/KpiCard";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatMoney } from "../../lib/format";
import type { POSDashboardData } from "../../types/api";

export function POSDashboardPage() {
  const [data, setData] = useState<POSDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const res = await apiRequest<POSDashboardData>("/dashboard/");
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
    <AppShell headerTitle="Point of Sale Terminal">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
        <div>
          <h1 className="font-headline text-headline-md text-on-surface">
            POS Dashboard
          </h1>
          <p className="font-body text-body-md text-on-surface-variant mt-xs">
            Cash ticket sales terminal for your organizer-assigned events.
          </p>
        </div>
        <div className="flex gap-sm">
          <Link to="/pos/sales">
            <Button variant="secondary" icon="receipt_long">
              My Sales
            </Button>
          </Link>
          <Link to="/pos/sell">
            <Button icon="point_of_sale">Sell Tickets</Button>
          </Link>
        </div>
      </div>

      {loading ? (
        <Spinner label="Loading POS summary..." />
      ) : error ? (
        <Alert message={error} />
      ) : data ? (
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-lg">
          <KpiCard
            label="Total Cash Collected"
            value={formatMoney(data.total_cash_collected)}
            highlighted
          />
          <KpiCard label="Cash Sales Completed" value={String(data.total_sales_count)} />
          <KpiCard label="Tickets Issued" value={String(data.total_tickets_sold)} />
          <KpiCard
            label="Assigned Events"
            value={String(data.assigned_events_count)}
            sublabel="Published events you can sell"
          />
        </section>
      ) : null}
    </AppShell>
  );
}
