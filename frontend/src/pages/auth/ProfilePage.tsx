import { useState, type FormEvent } from "react";
import { AppShell } from "../../components/layout/AppShell";
import { Alert } from "../../components/ui/Alert";
import { Badge, statusToBadge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { useAuth } from "../../contexts/AuthContext";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import type { OrganizerProfileDetail, User } from "../../types/api";

export function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [phone, setPhone] = useState(user?.phone ?? "");
  const [orgName, setOrgName] = useState(
    user?.organizer_profile?.organization_name ?? "",
  );
  const [orgPhone, setOrgPhone] = useState(user?.organizer_profile?.phone ?? "");
  const [orgDesc, setOrgDesc] = useState(
    user?.organizer_profile?.description ?? "",
  );

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null,
  );
  const [saving, setSaving] = useState(false);

  if (!user) return null;

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      await apiRequest<User>("/auth/me/", {
        method: "PATCH",
        body: { full_name: fullName, phone },
      });
      if (user.role === "ORGANIZER" && user.organizer_status === "APPROVED") {
        await apiRequest<OrganizerProfileDetail>("/organizer/profile/", {
          method: "PATCH",
          body: {
            organization_name: orgName,
            phone: orgPhone,
            description: orgDesc,
          },
        });
      }
      await refreshUser();
      setFeedback({ type: "success", text: "Profile updated successfully." });
    } catch (err) {
      setFeedback({ type: "error", text: extractFieldErrors(err) });
    } finally {
      setSaving(false);
    }
  };

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      await apiRequest<void>("/auth/change-password/", {
        method: "POST",
        body: {
          current_password: currentPassword,
          new_password: newPassword,
        },
      });
      setCurrentPassword("");
      setNewPassword("");
      setFeedback({ type: "success", text: "Password updated successfully." });
    } catch (err) {
      setFeedback({ type: "error", text: extractFieldErrors(err) });
    } finally {
      setSaving(false);
    }
  };

  const orgBadge = user.organizer_status ? statusToBadge(user.organizer_status) : null;

  return (
    <AppShell>
      <div className="flex items-center justify-between">
        <h1 className="font-headline text-headline-lg text-on-surface">Profile & Security</h1>
        {orgBadge && user.organizer_status ? (
          <Badge variant={orgBadge.variant} icon={orgBadge.icon}>
            Organizer: {user.organizer_status}
          </Badge>
        ) : null}
      </div>

      {feedback ? (
        <Alert
          variant={feedback.type}
          message={feedback.text}
          onDismiss={() => setFeedback(null)}
        />
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-xl">
        <section className="bg-surface border border-outline rounded p-xl flex flex-col gap-md">
          <h2 className="font-title text-title-lg text-on-surface">Account Details</h2>
          <form onSubmit={(e) => void handleSaveProfile(e)} className="flex flex-col gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface-variant">Email</span>
              <input
                type="email"
                disabled
                value={user.email}
                className="w-full min-h-touch-target px-md py-sm rounded border border-outline bg-surface-variant text-body-lg text-on-surface-variant"
              />
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Full name</span>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
              />
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Phone</span>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
              />
            </label>

            {user.role === "ORGANIZER" && user.organizer_status === "APPROVED" ? (
              <>
                <hr className="border-outline" />
                <h3 className="font-title text-title-md text-on-surface">
                  Organization Profile
                </h3>
                <label className="flex flex-col gap-xs">
                  <span className="font-label text-label-md text-on-surface">
                    Organization name
                  </span>
                  <input
                    type="text"
                    required
                    value={orgName}
                    onChange={(e) => setOrgName(e.target.value)}
                    className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
                  />
                </label>
                <label className="flex flex-col gap-xs">
                  <span className="font-label text-label-md text-on-surface">
                    Business phone
                  </span>
                  <input
                    type="tel"
                    value={orgPhone}
                    onChange={(e) => setOrgPhone(e.target.value)}
                    className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
                  />
                </label>
                <label className="flex flex-col gap-xs">
                  <span className="font-label text-label-md text-on-surface">Description</span>
                  <textarea
                    rows={3}
                    value={orgDesc}
                    onChange={(e) => setOrgDesc(e.target.value)}
                    className="w-full px-md py-sm rounded border border-outline-strong bg-surface text-body-md text-on-surface"
                  />
                </label>
              </>
            ) : null}

            <div className="pt-sm">
              <Button type="submit" disabled={saving}>
                {saving ? "Saving..." : "Save changes"}
              </Button>
            </div>
          </form>
        </section>

        <section className="bg-surface border border-outline rounded p-xl flex flex-col gap-md">
          <h2 className="font-title text-title-lg text-on-surface">Change Password</h2>
          <form onSubmit={(e) => void handleChangePassword(e)} className="flex flex-col gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Current password</span>
              <input
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
              />
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">New password</span>
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
              />
            </label>
            <div className="pt-sm">
              <Button type="submit" variant="secondary" disabled={saving}>
                Update password
              </Button>
            </div>
          </form>
        </section>
      </div>
    </AppShell>
  );
}
