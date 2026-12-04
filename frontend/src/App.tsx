import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { Spinner } from "./components/ui/Spinner";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { AdminDashboardPage } from "./pages/admin/AdminDashboardPage";
import { AdminEventsPage } from "./pages/admin/AdminEventsPage";
import { AdminOrganizersPage } from "./pages/admin/AdminOrganizersPage";
import { AdminPayoutsPage } from "./pages/admin/AdminPayoutsPage";
import { AdminSettingsPage } from "./pages/admin/AdminSettingsPage";
import { AdminTransactionsPage } from "./pages/admin/AdminTransactionsPage";
import { AdminUsersPage } from "./pages/admin/AdminUsersPage";
import { AttendeeDashboardPage } from "./pages/attendee/AttendeeDashboardPage";
import { BookingDetailPage } from "./pages/attendee/BookingDetailPage";
import { MyBookingsPage } from "./pages/attendee/MyBookingsPage";
import { MyTicketsPage } from "./pages/attendee/MyTicketsPage";
import { LoginPage } from "./pages/auth/LoginPage";
import { ProfilePage } from "./pages/auth/ProfilePage";
import { RegisterOrganizerPage } from "./pages/auth/RegisterOrganizerPage";
import { RegisterPage } from "./pages/auth/RegisterPage";
import { OrganizerDashboardPage } from "./pages/organizer/OrganizerDashboardPage";
import { OrganizerEventManagePage } from "./pages/organizer/OrganizerEventManagePage";
import { OrganizerEventsPage } from "./pages/organizer/OrganizerEventsPage";
import { OrganizerPayoutsPage } from "./pages/organizer/OrganizerPayoutsPage";
import { OrganizerStaffPage } from "./pages/organizer/OrganizerStaffPage";
import { POSDashboardPage } from "./pages/pos/POSDashboardPage";
import { POSSalesHistoryPage } from "./pages/pos/POSSalesHistoryPage";
import { POSSellPage } from "./pages/pos/POSSellPage";
import { EventDetailPage } from "./pages/public/EventDetailPage";
import { EventsListPage } from "./pages/public/EventsListPage";
import { ScannerAttendancePage } from "./pages/scanner/ScannerAttendancePage";
import { ScannerDashboardPage } from "./pages/scanner/ScannerDashboardPage";
import { ScannerValidatePage } from "./pages/scanner/ScannerValidatePage";
import { ForbiddenPage, NotFoundPage } from "./pages/shared/StatusPages";
import type { UserRole } from "./types/api";
import type { ReactNode } from "react";

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <Spinner label="Restoring session..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function RoleRoute({
  allowedRoles,
  children,
}: {
  allowedRoles: UserRole[];
  children: ReactNode;
}) {
  const { user, isLoading } = useAuth();
  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <Spinner label="Checking permissions..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (!allowedRoles.includes(user.role)) {
    return <ForbiddenPage />;
  }
  return <>{children}</>;
}

export function AppRoutes() {
  return (
    <Routes>
      {/* Public Discovery & Auth */}
      <Route path="/" element={<Navigate to="/events" replace />} />
      <Route path="/events" element={<EventsListPage />} />
      <Route path="/events/:id" element={<EventDetailPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/register-organizer" element={<RegisterOrganizerPage />} />
      <Route path="/forbidden" element={<ForbiddenPage />} />

      {/* Shared Authenticated Profile */}
      <Route
        path="/profile"
        element={
          <ProtectedRoute>
            <ProfilePage />
          </ProtectedRoute>
        }
      />

      {/* Attendee Portal */}
      <Route
        path="/attendee/dashboard"
        element={
          <RoleRoute allowedRoles={["ATTENDEE"]}>
            <AttendeeDashboardPage />
          </RoleRoute>
        }
      />
      <Route
        path="/attendee/bookings"
        element={
          <RoleRoute allowedRoles={["ATTENDEE"]}>
            <MyBookingsPage />
          </RoleRoute>
        }
      />
      <Route
        path="/attendee/bookings/:id"
        element={
          <RoleRoute allowedRoles={["ATTENDEE"]}>
            <BookingDetailPage />
          </RoleRoute>
        }
      />
      <Route
        path="/attendee/tickets"
        element={
          <RoleRoute allowedRoles={["ATTENDEE"]}>
            <MyTicketsPage />
          </RoleRoute>
        }
      />

      {/* Organizer Portal */}
      <Route
        path="/organizer/dashboard"
        element={
          <RoleRoute allowedRoles={["ORGANIZER"]}>
            <OrganizerDashboardPage />
          </RoleRoute>
        }
      />
      <Route
        path="/organizer/events"
        element={
          <RoleRoute allowedRoles={["ORGANIZER"]}>
            <OrganizerEventsPage />
          </RoleRoute>
        }
      />
      <Route
        path="/organizer/events/:id"
        element={
          <RoleRoute allowedRoles={["ORGANIZER"]}>
            <OrganizerEventManagePage />
          </RoleRoute>
        }
      />
      <Route
        path="/organizer/pos-accounts"
        element={
          <RoleRoute allowedRoles={["ORGANIZER"]}>
            <OrganizerStaffPage staffRole="POS" />
          </RoleRoute>
        }
      />
      <Route
        path="/organizer/scanner-accounts"
        element={
          <RoleRoute allowedRoles={["ORGANIZER"]}>
            <OrganizerStaffPage staffRole="SCANNER" />
          </RoleRoute>
        }
      />
      <Route
        path="/organizer/payouts"
        element={
          <RoleRoute allowedRoles={["ORGANIZER"]}>
            <OrganizerPayoutsPage />
          </RoleRoute>
        }
      />

      {/* Admin Portal */}
      <Route
        path="/admin/dashboard"
        element={
          <RoleRoute allowedRoles={["ADMIN"]}>
            <AdminDashboardPage />
          </RoleRoute>
        }
      />
      <Route
        path="/admin/organizers"
        element={
          <RoleRoute allowedRoles={["ADMIN"]}>
            <AdminOrganizersPage />
          </RoleRoute>
        }
      />
      <Route
        path="/admin/users"
        element={
          <RoleRoute allowedRoles={["ADMIN"]}>
            <AdminUsersPage />
          </RoleRoute>
        }
      />
      <Route
        path="/admin/events"
        element={
          <RoleRoute allowedRoles={["ADMIN"]}>
            <AdminEventsPage />
          </RoleRoute>
        }
      />
      <Route
        path="/admin/payouts"
        element={
          <RoleRoute allowedRoles={["ADMIN"]}>
            <AdminPayoutsPage />
          </RoleRoute>
        }
      />
      <Route
        path="/admin/transactions"
        element={
          <RoleRoute allowedRoles={["ADMIN"]}>
            <AdminTransactionsPage />
          </RoleRoute>
        }
      />
      <Route
        path="/admin/settings"
        element={
          <RoleRoute allowedRoles={["ADMIN"]}>
            <AdminSettingsPage />
          </RoleRoute>
        }
      />

      {/* POS Portal */}
      <Route
        path="/pos/dashboard"
        element={
          <RoleRoute allowedRoles={["POS"]}>
            <POSDashboardPage />
          </RoleRoute>
        }
      />
      <Route
        path="/pos/sell"
        element={
          <RoleRoute allowedRoles={["POS"]}>
            <POSSellPage />
          </RoleRoute>
        }
      />
      <Route
        path="/pos/sales"
        element={
          <RoleRoute allowedRoles={["POS"]}>
            <POSSalesHistoryPage />
          </RoleRoute>
        }
      />

      {/* Scanner Portal */}
      <Route
        path="/scanner/dashboard"
        element={
          <RoleRoute allowedRoles={["SCANNER"]}>
            <ScannerDashboardPage />
          </RoleRoute>
        }
      />
      <Route
        path="/scanner/validate"
        element={
          <RoleRoute allowedRoles={["SCANNER"]}>
            <ScannerValidatePage />
          </RoleRoute>
        }
      />
      <Route
        path="/scanner/attendance"
        element={
          <RoleRoute allowedRoles={["SCANNER"]}>
            <ScannerAttendancePage />
          </RoleRoute>
        }
      />

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
}
