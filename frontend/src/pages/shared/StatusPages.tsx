import { Link } from "react-router-dom";
import { PublicLayout } from "../../components/layout/PublicNavbar";
import { Button } from "../../components/ui/Button";
import { getHomePathForRole, useAuth } from "../../contexts/AuthContext";

export function ForbiddenPage() {
  const { user } = useAuth();
  const homePath = user ? getHomePathForRole(user.role) : "/events";

  return (
    <PublicLayout>
      <div className="max-w-lg mx-auto bg-surface border border-outline rounded p-2xl text-center flex flex-col items-center gap-md">
        <span
          className="material-symbols-outlined text-[48px] text-error"
          aria-hidden="true"
        >
          lock
        </span>
        <h1 className="font-headline text-headline-lg text-on-surface">
          403 — Access Forbidden
        </h1>
        <p className="font-body text-body-md text-on-surface-variant">
          Your current account role does not have permission to view this page.
        </p>
        <Link to={homePath}>
          <Button icon="home">Go to My Dashboard</Button>
        </Link>
      </div>
    </PublicLayout>
  );
}

export function NotFoundPage() {
  return (
    <PublicLayout>
      <div className="max-w-lg mx-auto bg-surface border border-outline rounded p-2xl text-center flex flex-col items-center gap-md">
        <span
          className="material-symbols-outlined text-[48px] text-on-surface-variant"
          aria-hidden="true"
        >
          search_off
        </span>
        <h1 className="font-headline text-headline-lg text-on-surface">
          404 — Page Not Found
        </h1>
        <p className="font-body text-body-md text-on-surface-variant">
          The page or route you requested does not exist.
        </p>
        <Link to="/events">
          <Button icon="explore">Browse Events</Button>
        </Link>
      </div>
    </PublicLayout>
  );
}
