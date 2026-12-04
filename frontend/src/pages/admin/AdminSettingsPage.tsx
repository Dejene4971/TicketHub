import { useEffect, useState, type FormEvent } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateTime } from "../../lib/format";
import type { PlatformSettings } from "../../types/api";

export function AdminSettingsPage() {
  const [settings, setSettings] = useState<PlatformSettings | null>(null);
  const [feePercent, setFeePercent] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const res = await apiRequest<PlatformSettings>("/admin/platform-settings/");
        if (active) {
          setSettings(res);
          setFeePercent(res.fee_percent);
        }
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

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccessMsg("");
    try {
      const updated = await apiRequest<PlatformSettings>("/admin/platform-settings/", {
        method: "PATCH",
        body: { fee_percent: feePercent.trim() },
      });
      setSettings(updated);
      setFeePercent(updated.fee_percent);
      setSuccessMsg(`Platform fee updated to ${updated.fee_percent}%.`);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell headerTitle="Platform Settings">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">Platform Fee</h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          Configure the percentage fee deducted from ticket sales before net organizer earnings.
        </p>
      </div>

      {loading ? (
        <Spinner label="Loading platform settings..." />
      ) : (
        <section className="bg-surface border border-outline rounded p-xl max-w-lg">
          {error ? (
            <div className="mb-md">
              <Alert message={error} />
            </div>
          ) : null}
          {successMsg ? (
            <div className="mb-md">
              <Alert variant="success" message={successMsg} />
            </div>
          ) : null}

          <form onSubmit={handleSubmit} className="flex flex-col gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md">Platform Fee (%)</span>
              <input
                type="number"
                step="0.01"
                min="0"
                max="100"
                required
                value={feePercent}
                onChange={(e) => setFeePercent(e.target.value)}
                className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md font-mono"
              />
            </label>

            {settings ? (
              <p className="font-body text-body-sm text-on-surface-variant">
                Last updated: {formatDateTime(settings.updated_at)}
                {settings.updated_by_email ? ` by ${settings.updated_by_email}` : ""}
              </p>
            ) : null}

            <div>
              <Button type="submit" loading={saving} icon="save">
                Save Platform Fee
              </Button>
            </div>
          </form>
        </section>
      )}
    </AppShell>
  );
}
