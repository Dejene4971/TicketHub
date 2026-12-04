import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { getHomePathForRole, useAuth } from "../../contexts/AuthContext";
import { Button } from "../ui/Button";

export function PublicLayout({ children }: { children: ReactNode }) {
  const { user } = useAuth();

  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <header className="h-[64px] bg-surface border-b border-outline px-xl flex items-center justify-between gap-md">
        <Link to="/events" className="flex items-center gap-sm">
          <span className="inline-flex items-center justify-center w-[32px] h-[32px] rounded bg-primary text-on-primary">
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
              confirmation_number
            </span>
          </span>
          <span className="font-title text-title-md text-on-surface">TicketHub</span>
        </Link>

        <nav className="flex items-center gap-sm">
          <Link
            to="/events"
            className="px-md py-sm rounded font-label text-label-md text-on-surface-variant hover:bg-surface-variant hover:text-on-surface"
          >
            Events
          </Link>
          {user ? (
            <Link to={getHomePathForRole(user.role)}>
              <Button variant="primary">Go to Portal</Button>
            </Link>
          ) : (
            <>
              <Link to="/login">
                <Button variant="secondary">Log in</Button>
              </Link>
              <Link to="/register">
                <Button variant="primary">Sign up</Button>
              </Link>
            </>
          )}
        </nav>
      </header>
      <main className="flex-1 p-xl max-w-[1200px] w-full mx-auto flex flex-col gap-xl">
        {children}
      </main>
    </div>
  );
}
