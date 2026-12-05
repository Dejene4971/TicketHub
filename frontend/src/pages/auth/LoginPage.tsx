import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { PublicLayout } from "../../components/layout/PublicNavbar";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { getHomePathForRole, useAuth } from "../../contexts/AuthContext";
import { extractFieldErrors } from "../../lib/apiClient";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const loggedIn = await login(email, password);
      navigate(getHomePathForRole(loggedIn.role), { replace: true });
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
          <h1 className="font-headline text-headline-lg text-on-surface">Sign in</h1>
          <p className="font-body text-body-md text-on-surface-variant">
            Access your TicketHub account
          </p>
        </div>

        {error ? <Alert message={error} onDismiss={() => setError(null)} /> : null}

        <form onSubmit={(e) => void handleSubmit(e)} className="flex flex-col gap-md">
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Email</span>
            <input
              id="login-email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Password</span>
            <input
              id="login-password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full min-h-touch-target px-md py-sm rounded border border-outline-strong bg-surface text-body-lg text-on-surface"
            />
          </label>
          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Signing in..." : "Sign in"}
          </Button>
        </form>

        <div className="border-t border-outline pt-md flex flex-col gap-xs text-body-sm text-on-surface-variant">
          <p>
            New attendee?{" "}
            <Link to="/register" className="text-primary font-label hover:underline">
              Create attendee account
            </Link>
          </p>
          <p>
            Hosting events?{" "}
            <Link to="/register-organizer" className="text-primary font-label hover:underline">
              Register as an organizer
            </Link>
          </p>
        </div>
      </div>
    </PublicLayout>
  );
}
