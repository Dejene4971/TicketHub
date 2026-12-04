import type { ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { getHomePathForRole, useAuth } from "../../contexts/AuthContext";
import { Button } from "../ui/Button";

export function PublicLayout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen flex flex-col bg-background text-on-background">
      <header className="h-[64px] bg-surface border-b border-outline">
        <div className="h-full max-w-6xl w-full mx-auto px-xl flex items-center justify-between gap-md">
          <Link
            to="/events"
            className="flex items-center gap-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded"
          >
            <span className="inline-flex items-center justify-center w-[32px] h-[32px] rounded bg-primary text-on-primary">
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                confirmation_number
              </span>
            </span>
            <span className="font-title text-title-md text-on-surface">TicketHub</span>
          </Link>

          <nav aria-label="Primary navigation" className="flex items-center gap-sm">
            <NavLink
              to="/events"
              className={({ isActive }) =>
                `inline-flex items-center h-9 px-md rounded font-label text-label-md transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${
                  isActive
                    ? "bg-primary-container text-on-primary-container"
                    : "text-on-surface-variant hover:bg-surface-variant hover:text-on-surface"
                }`
              }
            >
              Events
            </NavLink>

            {user ? (
              <>
                <Link to={getHomePathForRole(user.role)} className="inline-flex items-center">
                  <Button variant="secondary" className="!min-h-0 h-9 px-md py-xs text-label-md">
                    Dashboard
                  </Button>
                </Link>
                <Button
                  variant="primary"
                  onClick={() => void handleLogout()}
                  className="!min-h-0 h-9 px-md py-xs text-label-md"
                >
                  Sign out
                </Button>
              </>
            ) : (
              <>
                <Link to="/login" className="inline-flex items-center">
                  <Button variant="secondary" className="!min-h-0 h-9 px-md py-xs text-label-md">
                    Sign in
                  </Button>
                </Link>
                <Link to="/register" className="inline-flex items-center">
                  <Button variant="primary" className="!min-h-0 h-9 px-md py-xs text-label-md">
                    Register
                  </Button>
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main className="flex-1 px-xl py-xl max-w-6xl w-full mx-auto flex flex-col gap-xl">
        {children}
      </main>
    </div>
  );
}
