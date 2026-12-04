import { useState, type ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import type { UserRole } from "../../types/api";
import { Badge } from "../ui/Badge";

export interface NavItem {
  to: string;
  label: string;
  icon: string;
}

function getNavItems(role: UserRole): NavItem[] {
  switch (role) {
    case "ADMIN":
      return [
        { to: "/admin/dashboard", label: "Dashboard", icon: "dashboard" },
        { to: "/admin/organizers", label: "Organizers", icon: "verified_user" },
        { to: "/admin/users", label: "Users", icon: "group" },
        { to: "/admin/events", label: "All Events", icon: "event" },
        { to: "/admin/payouts", label: "Payouts", icon: "payments" },
        { to: "/admin/transactions", label: "Ledger", icon: "receipt_long" },
        { to: "/admin/settings", label: "Platform Fee", icon: "tune" },
        { to: "/profile", label: "Account", icon: "person" },
      ];
    case "ORGANIZER":
      return [
        { to: "/organizer/dashboard", label: "Dashboard", icon: "dashboard" },
        { to: "/organizer/events", label: "Events", icon: "event" },
        { to: "/organizer/pos-accounts", label: "POS accounts", icon: "point_of_sale" },
        { to: "/organizer/scanner-accounts", label: "Scanner accounts", icon: "qr_code_scanner" },
        { to: "/organizer/payouts", label: "Payouts", icon: "payments" },
        { to: "/profile", label: "Profile", icon: "person" },
      ];
    case "POS":
      return [
        { to: "/pos/dashboard", label: "Dashboard", icon: "dashboard" },
        { to: "/pos/sell", label: "Sell Tickets", icon: "point_of_sale" },
        { to: "/pos/sales", label: "My Sales", icon: "receipt_long" },
        { to: "/profile", label: "Account", icon: "person" },
      ];
    case "SCANNER":
      return [
        { to: "/scanner/dashboard", label: "Dashboard", icon: "dashboard" },
        { to: "/scanner/validate", label: "Scan & Validate", icon: "qr_code_scanner" },
        { to: "/scanner/attendance", label: "Attendance", icon: "fact_check" },
        { to: "/profile", label: "Account", icon: "person" },
      ];
    case "ATTENDEE":
    default:
      return [
        { to: "/attendee/dashboard", label: "Dashboard", icon: "dashboard" },
        { to: "/events", label: "Browse Events", icon: "explore" },
        { to: "/attendee/bookings", label: "My Bookings", icon: "receipt_long" },
        { to: "/attendee/tickets", label: "My Tickets", icon: "confirmation_number" },
        { to: "/profile", label: "Profile", icon: "person" },
      ];
  }
}

function getRoleLabel(role: UserRole): string {
  switch (role) {
    case "ADMIN":
      return "Administrator";
    case "ORGANIZER":
      return "Organizer";
    case "POS":
      return "Point of Sale";
    case "SCANNER":
      return "Scanner";
    case "ATTENDEE":
      return "Attendee";
  }
}

export function AppShell({
  headerTitle,
  children,
}: {
  headerTitle?: string;
  children: ReactNode;
}) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  if (!user) return null;

  const navItems = getNavItems(user.role);
  const contextTitle =
    headerTitle ||
    (user.role === "ORGANIZER" && user.organizer_profile
      ? user.organizer_profile.organization_name
      : "TicketHub Portal");

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const renderNavLinks = (onSelect?: () => void) => (
    <nav aria-label="Portal navigation" className="p-md flex flex-col gap-xs">
      {navItems.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          onClick={onSelect}
          className={({ isActive }) =>
            `flex items-center gap-sm px-md py-sm rounded font-label text-label-md transition-colors duration-state-change ${
              isActive
                ? "bg-primary-container text-on-primary-container"
                : "text-on-surface-variant hover:bg-surface-variant hover:text-on-surface"
            }`
          }
        >
          <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
            {item.icon}
          </span>
          <span>{item.label}</span>
        </NavLink>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen flex bg-background text-on-background">
      {/* Desktop Left Sidebar */}
      <aside className="w-[240px] bg-surface border-r border-outline min-h-screen hidden lg:flex flex-col shrink-0">
        <Link
          to="/events"
          className="h-[64px] px-lg border-b border-outline flex items-center gap-sm"
        >
          <span className="inline-flex items-center justify-center w-[32px] h-[32px] rounded bg-primary text-on-primary">
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
              confirmation_number
            </span>
          </span>
          <span className="font-title text-title-md text-on-surface">TicketHub</span>
        </Link>
        {renderNavLinks()}
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen ? (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-50 w-[260px] bg-surface border-r border-outline min-h-screen flex flex-col">
            <div className="h-[64px] px-lg border-b border-outline flex items-center justify-between">
              <Link
                to="/events"
                onClick={() => setMobileMenuOpen(false)}
                className="flex items-center gap-sm"
              >
                <span className="inline-flex items-center justify-center w-[32px] h-[32px] rounded bg-primary text-on-primary">
                  <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                    confirmation_number
                  </span>
                </span>
                <span className="font-title text-title-md text-on-surface">TicketHub</span>
              </Link>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close menu"
                className="min-h-touch-target w-[44px] flex items-center justify-center rounded text-on-surface-variant"
              >
                <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                  close
                </span>
              </button>
            </div>
            {renderNavLinks(() => setMobileMenuOpen(false))}
          </aside>
        </div>
      ) : null}

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-[64px] bg-surface border-b border-outline px-xl flex items-center justify-between gap-md">
          <div className="flex items-center gap-sm min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation"
              className="lg:hidden min-h-touch-target w-[44px] -ml-sm flex items-center justify-center rounded text-on-surface-variant hover:bg-surface-variant"
            >
              <span className="material-symbols-outlined text-[22px]" aria-hidden="true">
                menu
              </span>
            </button>
            <span className="font-title text-title-md text-on-surface truncate">
              {contextTitle}
            </span>
          </div>
          <div className="flex items-center gap-sm">
            <span className="hidden sm:inline font-label text-label-md text-on-surface">
              {user.full_name}
            </span>
            <Badge variant="primary">{getRoleLabel(user.role)}</Badge>
            <button
              type="button"
              onClick={() => void handleLogout()}
              className="inline-flex items-center gap-xs min-h-touch-target px-md py-xs rounded border border-outline-strong bg-surface text-on-surface-variant hover:bg-surface-variant hover:text-on-surface font-label text-label-md"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                logout
              </span>
              <span className="hidden sm:inline">Log out</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-xl flex flex-col gap-xl max-w-[1200px] w-full">
          {children}
        </main>
      </div>
    </div>
  );
}
