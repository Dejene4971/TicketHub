import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Modal } from "../../components/ui/Modal";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { useAuth } from "../../contexts/AuthContext";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateShort } from "../../lib/format";
import type { EventSummary, PaginatedResponse, StaffAccount } from "../../types/api";

interface OrganizerStaffPageProps {
  staffRole: "POS" | "SCANNER";
}

export function OrganizerStaffPage({ staffRole }: OrganizerStaffPageProps) {
  const { user } = useAuth();
  const isApproved = user?.organizer_status === "APPROVED";
  const endpointBase =
    staffRole === "POS" ? "/organizer/pos-accounts/" : "/organizer/scanner-accounts/";
  const label = staffRole === "POS" ? "POS Accounts" : "Scanner Accounts";
  const singular = staffRole === "POS" ? "POS Staff" : "Scanner Staff";

  const [accounts, setAccounts] = useState<StaffAccount[]>([]);
  const [events, setEvents] = useState<EventSummary[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Create modal
  const [createOpen, setCreateOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");

  // Assign events modal
  const [assignTarget, setAssignTarget] = useState<StaffAccount | null>(null);
  const [selectedEventIds, setSelectedEventIds] = useState<number[]>([]);
  const [assigning, setAssigning] = useState(false);

  // Reset password / edit modal
  const [editTarget, setEditTarget] = useState<StaffAccount | null>(null);
  const [editName, setEditName] = useState("");
  const [editPhone, setEditPhone] = useState("");
  const [editPassword, setEditPassword] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  const loadData = useCallback(async () => {
    if (!isApproved) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [staffRes, evRes] = await Promise.all([
        apiRequest<PaginatedResponse<StaffAccount>>(endpointBase, { params: { page } }),
        apiRequest<PaginatedResponse<EventSummary>>("/organizer/events/", {
          params: { page: 1 },
        }),
      ]);
      setAccounts(staffRes.results);
      setCount(staffRes.count);
      setEvents(evRes.results);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [endpointBase, isApproved, page]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setCreateError("");
    setCreating(true);
    try {
      await apiRequest<StaffAccount>(endpointBase, {
        method: "POST",
        body: {
          email: email.trim(),
          full_name: fullName.trim(),
          phone: phone.trim(),
          password,
        },
      });
      setCreateOpen(false);
      setEmail("");
      setFullName("");
      setPhone("");
      setPassword("");
      setSuccessMsg(`${singular} account created.`);
      await loadData();
    } catch (err) {
      setCreateError(extractFieldErrors(err));
    } finally {
      setCreating(false);
    }
  };

  const handleToggleActive = async (acc: StaffAccount) => {
    setError("");
    setSuccessMsg("");
    try {
      await apiRequest(`${endpointBase}${acc.id}/`, {
        method: "PATCH",
        body: { is_active: !acc.is_active },
      });
      setSuccessMsg(`${acc.full_name} is now ${!acc.is_active ? "active" : "deactivated"}.`);
      await loadData();
    } catch (err) {
      setError(extractFieldErrors(err));
    }
  };

  const openAssignModal = (acc: StaffAccount) => {
    setAssignTarget(acc);
    setSelectedEventIds(acc.assigned_events.map((e) => e.id));
  };

  const toggleEventSelection = (eventId: number) => {
    setSelectedEventIds((prev) =>
      prev.includes(eventId) ? prev.filter((id) => id !== eventId) : [...prev, eventId],
    );
  };

  const handleSaveAssignments = async () => {
    if (!assignTarget) return;
    setAssigning(true);
    setError("");
    try {
      await apiRequest(`${endpointBase}${assignTarget.id}/events/`, {
        method: "PUT",
        body: { event_ids: selectedEventIds },
      });
      setAssignTarget(null);
      setSuccessMsg("Event assignments updated.");
      await loadData();
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setAssigning(false);
    }
  };

  const openEditModal = (acc: StaffAccount) => {
    setEditTarget(acc);
    setEditName(acc.full_name);
    setEditPhone(acc.phone);
    setEditPassword("");
  };

  const handleSaveEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;
    setSavingEdit(true);
    setError("");
    try {
      const payload: Record<string, string> = {
        full_name: editName.trim(),
        phone: editPhone.trim(),
      };
      if (editPassword.trim()) {
        payload.password = editPassword;
      }
      await apiRequest(`${endpointBase}${editTarget.id}/`, {
        method: "PATCH",
        body: payload,
      });
      setEditTarget(null);
      setSuccessMsg("Staff account updated.");
      await loadData();
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setSavingEdit(false);
    }
  };

  return (
    <AppShell headerTitle={label}>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
        <div>
          <h1 className="font-headline text-headline-md text-on-surface">{label}</h1>
          <p className="font-body text-body-md text-on-surface-variant mt-xs">
            {staffRole === "POS"
              ? "Manage cashiers who issue walk-in POS tickets for your assigned events."
              : "Manage gate staff who scan QR codes and verify attendance at your events."}
          </p>
        </div>
        {isApproved ? (
          <Button icon="person_add" onClick={() => setCreateOpen(true)}>
            Add {singular}
          </Button>
        ) : null}
      </div>

      {!isApproved ? (
        <Alert
          variant="warning"
          message="Your organizer account must be approved before managing staff accounts."
        />
      ) : (
        <>
          {error ? <Alert message={error} onDismiss={() => setError("")} /> : null}
          {successMsg ? (
            <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg("")} />
          ) : null}

          {loading ? (
            <Spinner label={`Loading ${label.toLowerCase()}...`} />
          ) : accounts.length === 0 ? (
            <EmptyState
              icon={staffRole === "POS" ? "point_of_sale" : "qr_code_scanner"}
              title={`No ${label.toLowerCase()} yet`}
              description={`Create a ${singular.toLowerCase()} login and assign it to one or more of your events.`}
              action={
                <Button icon="person_add" onClick={() => setCreateOpen(true)}>
                  Add {singular}
                </Button>
              }
            />
          ) : (
            <section className="bg-surface border border-outline rounded overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-outline bg-background">
                      <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                        Staff Member
                      </th>
                      <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                        Assigned Events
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
                    {accounts.map((acc) => {
                      const statusLabel = acc.is_active ? "ACTIVE" : "CANCELLED";
                      const badge = statusToBadge(statusLabel);
                      return (
                        <tr key={acc.id}>
                          <td className="py-md px-lg">
                            <p className="font-title text-title-md text-on-surface">
                              {acc.full_name}
                            </p>
                            <p className="font-mono text-body-sm text-on-surface-variant">
                              {acc.email}
                            </p>
                          </td>
                          <td className="py-md px-lg">
                            {acc.assigned_events.length === 0 ? (
                              <span className="font-body text-body-sm text-on-surface-variant">
                                None assigned
                              </span>
                            ) : (
                              <div className="flex flex-wrap gap-xs">
                                {acc.assigned_events.map((ev) => (
                                  <Badge key={ev.id} variant="primary">
                                    {ev.title}
                                  </Badge>
                                ))}
                              </div>
                            )}
                          </td>
                          <td className="py-md px-lg">
                            <Badge variant={badge.variant} icon={badge.icon}>
                              {acc.is_active ? "Active" : "Inactive"}
                            </Badge>
                          </td>
                          <td className="py-md px-lg text-right">
                            <div className="inline-flex flex-wrap justify-end gap-xs">
                              <Button
                                variant="secondary"
                                icon="event_available"
                                onClick={() => openAssignModal(acc)}
                              >
                                Assign Events
                              </Button>
                              <Button
                                variant="ghost"
                                icon="edit"
                                onClick={() => openEditModal(acc)}
                              >
                                Edit
                              </Button>
                              <Button
                                variant="ghost"
                                icon={acc.is_active ? "person_off" : "person"}
                                onClick={() => void handleToggleActive(acc)}
                              >
                                {acc.is_active ? "Deactivate" : "Activate"}
                              </Button>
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
        </>
      )}

      {/* Create Staff Modal */}
      <Modal
        open={createOpen}
        title={`Add ${singular}`}
        onClose={() => setCreateOpen(false)}
      >
        <form onSubmit={handleCreate} className="flex flex-col gap-md">
          {createError ? <Alert message={createError} /> : null}
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Full Name</span>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Email</span>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Phone</span>
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Initial Password</span>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <div className="flex justify-end gap-md pt-sm">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setCreateOpen(false)}
              disabled={creating}
            >
              Cancel
            </Button>
            <Button type="submit" loading={creating} icon="person_add">
              Create Account
            </Button>
          </div>
        </form>
      </Modal>

      {/* Assign Events Modal */}
      <Modal
        open={Boolean(assignTarget)}
        title={`Assign Events — ${assignTarget?.full_name ?? ""}`}
        onClose={() => setAssignTarget(null)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setAssignTarget(null)}>
              Cancel
            </Button>
            <Button loading={assigning} icon="save" onClick={() => void handleSaveAssignments()}>
              Save Assignments
            </Button>
          </>
        }
      >
        {events.length === 0 ? (
          <p className="font-body text-body-md text-on-surface-variant">
            You have no events yet. Create an event first.
          </p>
        ) : (
          <div className="flex flex-col gap-sm">
            {events.map((ev) => (
              <label
                key={ev.id}
                className="flex items-start gap-sm p-sm rounded border border-outline bg-background cursor-pointer"
              >
                <input
                  type="checkbox"
                  checked={selectedEventIds.includes(ev.id)}
                  onChange={() => toggleEventSelection(ev.id)}
                  className="mt-xs"
                />
                <div className="flex-1">
                  <p className="font-title text-title-md text-on-surface">{ev.title}</p>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    {formatDateShort(ev.starts_at)} • {ev.venue} ({ev.status})
                  </p>
                </div>
              </label>
            ))}
          </div>
        )}
      </Modal>

      {/* Edit Staff Modal */}
      <Modal
        open={Boolean(editTarget)}
        title={`Edit ${editTarget?.full_name ?? "Staff"}`}
        onClose={() => setEditTarget(null)}
      >
        <form onSubmit={handleSaveEdit} className="flex flex-col gap-md">
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Full Name</span>
            <input
              type="text"
              required
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">Phone</span>
            <input
              type="tel"
              value={editPhone}
              onChange={(e) => setEditPhone(e.target.value)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md">New Password (leave blank to keep)</span>
            <input
              type="password"
              minLength={8}
              value={editPassword}
              onChange={(e) => setEditPassword(e.target.value)}
              className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
            />
          </label>
          <div className="flex justify-end gap-md pt-sm">
            <Button type="button" variant="secondary" onClick={() => setEditTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" loading={savingEdit} icon="save">
              Save Changes
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
