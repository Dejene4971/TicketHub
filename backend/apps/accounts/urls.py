"""URL routing for accounts, authentication, organizer profile, and admin user endpoints."""

from django.urls import path

from apps.accounts.views import (
    AdminOrganizerApproveView,
    AdminOrganizerListView,
    AdminOrganizerRejectView,
    AdminUserListView,
    AdminUserUpdateView,
    AttendeeRegisterView,
    ChangePasswordView,
    CustomTokenRefreshView,
    LoginView,
    LogoutView,
    MeView,
    OrganizerProfileView,
    OrganizerRegisterView,
)

urlpatterns = [
    # Authentication & self-service profile
    path("auth/register/", AttendeeRegisterView.as_view(), name="auth-register"),
    path(
        "auth/organizer/register/",
        OrganizerRegisterView.as_view(),
        name="auth-organizer-register",
    ),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/token/refresh/", CustomTokenRefreshView.as_view(), name="auth-token-refresh"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    # Organizer profile
    path("organizer/profile/", OrganizerProfileView.as_view(), name="organizer-profile"),
    # Admin organizer & user management
    path("admin/organizers/", AdminOrganizerListView.as_view(), name="admin-organizer-list"),
    path(
        "admin/organizers/<int:pk>/approve/",
        AdminOrganizerApproveView.as_view(),
        name="admin-organizer-approve",
    ),
    path(
        "admin/organizers/<int:pk>/reject/",
        AdminOrganizerRejectView.as_view(),
        name="admin-organizer-reject",
    ),
    path("admin/users/", AdminUserListView.as_view(), name="admin-user-list"),
    path("admin/users/<int:pk>/", AdminUserUpdateView.as_view(), name="admin-user-update"),
]
