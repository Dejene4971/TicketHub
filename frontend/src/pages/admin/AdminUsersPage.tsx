import { useCallback, useEffect, useState } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Pagination } from "../../components/ui/Pagination";
import { Spinner } from "../../components/ui/Spinner";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import { formatDateShort } from "../../lib/format";
import type { AdminUserItem, PaginatedResponse, UserRole } from "../../types/api";

const ROLES: UserRole[] = ["ADMIN", "ORGANIZER", "ATTENDEE", "POS", "SCANNER"];

export function AdminUsersPage() {
  const [users, setUsers] = useState<AdminUserItem[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [roleFilter, setRoleFilter] = useState("");
  const [activeFilter, setActiveFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest<PaginatedResponse<AdminUserItem>>("/admin/users/", {
        params: {
          page,
          role: roleFilter || undefined,
          is_active: activeFilter || undefined,
          search: search.trim() || undefined,
        },
      });
      setUsers(res.results);
      setCount(res.count);
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setLoading(false);
    }
  }, [page, roleFilter, activeFilter, search]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const handleToggleActive = async (u: AdminUserItem) => {
    setError("");
    setSuccessMsg("");
    try {
      await apiRequest(`/admin/users/${u.id}/`, {
        method: "PATCH",
        body: { is_active: !u.is_active },
      });
      setSuccessMsg(`${u.email} ${!u.is_active ? "activated" : "deactivated"}.`);
      await loadUsers();
    } catch (err) {
      setError(extractFieldErrors(err));
    }
  };

  return (
    <AppShell headerTitle="User Management">
      <div>
        <h1 className="font-headline text-headline-md text-on-surface">Users</h1>
        <p className="font-body text-body-md text-on-surface-variant mt-xs">
          Inspect all user accounts across roles and activate or deactivate access.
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
          placeholder="Search name or email..."
          className="flex-1 min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        />
        <select
          aria-label="Filter role"
          value={roleFilter}
          onChange={(e) => {
            setRoleFilter(e.target.value);
            setPage(1);
          }}
          className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        >
          <option value="">All Roles</option>
          {ROLES.map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter active status"
          value={activeFilter}
          onChange={(e) => {
            setActiveFilter(e.target.value);
            setPage(1);
          }}
          className="min-h-touch-target px-md py-sm rounded border border-outline bg-background text-body-md"
        >
          <option value="">All States</option>
          <option value="true">Active</option>
          <option value="false">Inactive</option>
        </select>
      </section>

      {error ? <Alert message={error} onDismiss={() => setError("")} /> : null}
      {successMsg ? (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg("")} />
      ) : null}

      {loading ? (
        <Spinner label="Loading users..." />
      ) : users.length === 0 ? (
        <EmptyState
          icon="group"
          title="No users match filters"
          description="Try clearing search or role filters."
        />
      ) : (
        <section className="bg-surface border border-outline rounded overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-outline bg-background">
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    User
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Role
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Joined
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant">
                    Status
                  </th>
                  <th className="py-md px-lg font-label text-label-md text-on-surface-variant text-right">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline">
                {users.map((u) => {
                  const badge = statusToBadge(u.is_active ? "ACTIVE" : "CANCELLED");
                  return (
                    <tr key={u.id}>
                      <td className="py-md px-lg">
                        <p className="font-title text-title-md text-on-surface">{u.full_name}</p>
                        <p className="font-mono text-body-sm text-on-surface-variant">{u.email}</p>
                      </td>
                      <td className="py-md px-lg">
                        <Badge variant="primary">{u.role}</Badge>
                      </td>
                      <td className="py-md px-lg font-body text-body-sm text-on-surface-variant">
                        {formatDateShort(u.date_joined)}
                      </td>
                      <td className="py-md px-lg">
                        <Badge variant={badge.variant} icon={badge.icon}>
                          {u.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </td>
                      <td className="py-md px-lg text-right">
                        <Button
                          variant={u.is_active ? "ghost" : "secondary"}
                          icon={u.is_active ? "person_off" : "person"}
                          onClick={() => void handleToggleActive(u)}
                        >
                          {u.is_active ? "Deactivate" : "Activate"}
                        </Button>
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
    </AppShell>
  );
}
