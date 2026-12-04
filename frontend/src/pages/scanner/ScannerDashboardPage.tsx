import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { KpiCard } from "../../components/ui/KpiCard";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import type { ScannerDashboardData } from "../../types/api";

export function ScannerDashboardPage() {
  const [data, setData] = useState<ScannerDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const res = await apiRequest<ScannerDashboardData>("/dashboard/");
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
    <AppShell headerTitle="Gate Scanner Terminal">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
        <div>
          <h1 className="font-headline text-headline-md text-on-surface">
            Scanner Dashboard
          </h1>
          <p className="font-body text-body-md text-on-surface-variant mt-xs">
            Validate attendee QR codes and monitor venue check-in progress.
          </p>
        </div>
        <div className="flex gap-sm">
          <Link to="/scanner/attendance">
            <Button variant="secondary" icon="fact_check">
              Attendance Log
            </Button>
          </Link>
          <Link to="/scanner/validate">
            <Button icon="qr_code_scanner">Scan & Validate</Button>
          </Link>
        </div>
      </div>

      {loading ? (
        <Spinner label="Loading scanner stats..." />
      ) : error ? (
        <Alert message={error} />
      ) : data ? (
        <section className="grid grid-cols-1 sm:grid-cols-3 gap-lg">
          <KpiCard
            label="My Scans Completed"
            value={String(data.total_check_ins)}
            highlighted
          />
          <KpiCard
            label="Assigned Events"
            value={String(data.assigned_events_count)}
            sublabel="Events authorized for check-in"
          />
          <KpiCard
            label="Total Assigned Event Check-Ins"
            value={String(data.assigned_events_total_check_ins)}
            sublabel="Across all scanners at your events"
          />
        </section>
      ) : null}
    </AppShell>
  );
}
