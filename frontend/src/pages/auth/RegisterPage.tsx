import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { PublicLayout } from "../../components/layout/PublicNavbar";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { useAuth } from "../../contexts/AuthContext";
import { apiRequest, extractFieldErrors } from "../../lib/apiClient";
import type { User } from "../../types/api";

export function RegisterPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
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
      await apiRequest<User>("/auth/register/", {
        method: "POST",
        auth: false,
        body: { full_name: fullName, email, phone, password },
      });
      await login(email, password);
      navigate("/events", { replace: true });
    } catch (err) {
      setError(extractFieldErrors(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <PublicLayout>
      <div className="max-w-md w-full mx-auto bg-surface border border-outline rounded p-xl flex flex-col gap-lg">
        <div>
          <h1 className="font-headline text-headline-lg text-on-surface">
            Attendee registration
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Create an account to book tickets online
          </p>
        </div>

        {error ? <Alert message={error} onDismiss={() => setError(null)} /> : null}

        <form onSubmit={(e) => void handleSubmit(e)} className="flex flex-col gap-md">
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Full name</span>
            <input
              id="register-full-name"
              name="full_name"
              type="text"
              autoComplete="name"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Email</span>
            <input
              id="register-email"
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
            <span className="font-label text-label-md text-on-surface">Phone (optional)</span>
            <input
              id="register-phone"
              name="phone"
              type="tel"
              autoComplete="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Password</span>
            <input
              id="register-password"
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
            {submitting ? "Creating account..." : "Create account"}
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
