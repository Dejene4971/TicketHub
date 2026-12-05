import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { PublicLayout } from "../../components/layout/PublicNavbar";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { useAuth } from "../../contexts/AuthContext";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import type { User } from "../../types/api";

export function RegisterOrganizerPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [organizationName, setOrganizationName] = useState("");
  const [description, setDescription] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await apiRequest<User>("/auth/organizer/register/", {
        method: "POST",
        auth: false,
        body: {
          full_name: fullName,
          organization_name: organizationName,
          description,
          email,
          phone,
          password,
        },
      });
      await login(email, password);
      navigate("/organizer/dashboard", { replace: true });
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <PublicLayout>
      <div className="max-w-lg w-full mx-auto bg-surface border border-outline rounded p-xl flex flex-col gap-lg">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">
            Organizer registration
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Your organization will require administrator approval before creating events.
          </p>
        </div>

        {error ? <Alert message={error} onDismiss={() => setError(null)} /> : null}

        <form onSubmit={(e) => void handleSubmit(e)} className="flex flex-col gap-md">
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Organization name</span>
            <input
              id="org-reg-name"
              name="organization_name"
              type="text"
              autoComplete="organization"
              required
              value={organizationName}
              onChange={(e) => setOrganizationName(e.target.value)}
              className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Contact full name</span>
            <input
              id="org-reg-full-name"
              name="full_name"
              type="text"
              autoComplete="name"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
            />
          </label>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-md">
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Email</span>
              <input
                id="org-reg-email"
                name="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
              />
            </label>
            <label className="flex flex-col gap-xs">
              <span className="font-label text-label-md text-on-surface">Phone</span>
              <input
                id="org-reg-phone"
                name="phone"
                type="tel"
                autoComplete="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
              />
            </label>
          </div>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Description</span>
            <textarea
              id="org-reg-description"
              name="description"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full px-md py-sm rounded border border-outline-strong bg-surface text-body-md text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Password</span>
            <input
              id="org-reg-password"
              name="password"
              type="password"
              autoComplete="new-password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
            />
          </label>
          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Submitting..." : "Register organization"}
          </Button>
        </form>

        <p className="text-body-sm text-on-surface-variant">
          Already registered?{" "}
          <Link to="/login" className="text-primary font-label hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </PublicLayout>
  );
}
