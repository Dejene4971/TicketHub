import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { KpiCard } from "../../components/ui/KpiCard";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import type { AttendeeDashboardData } from "../../types/api";

export function AttendeeDashboardPage() {
  const [data, setData] = useState<AttendeeDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const res = await apiRequest<AttendeeDashboardData>("/dashboard/");
        setData(res);
      } catch (err) {
        setError(extractFieldErrors(err));
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return (
    <AppShell headerTitle="Attendee Dashboard">
      <div className="flex flex-wrap items-center justify-between gap-md">
        <h1 className="font-headline text-headline-lg text-on-surface">Dashboard</h1>
        <Link to="/events">
          <Button variant="primary">Browse Events</Button>
        </Link>
      </div>

      {error ? <Alert message={error} onDismiss={() => setError(null)} /> : null}
      {loading || !data ? (
        <Spinner />
      ) : (
        <section className="grid grid-cols-1 md:grid-cols-4 gap-lg">
          <KpiCard label="Upcoming events" value={data.upcoming_events_count} highlighted />
          <KpiCard label="My tickets" value={data.total_tickets} />
          <KpiCard label="Confirmed bookings" value={data.confirmed_bookings} />
          <KpiCard label="Total bookings" value={data.total_bookings} />
        </section>
      )}
    </AppShell>
  );
}
