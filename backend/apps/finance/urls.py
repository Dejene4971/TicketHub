"""URL routing for finance, payouts, ledger, and platform settings."""

from django.urls import path

from apps.finance.views import (
    AdminOrganizerBalanceView,
    AdminPayoutApproveView,
    AdminPayoutListView,
    AdminPayoutRejectView,
    AdminPlatformSettingsView,
    AdminTransactionListView,
    OrganizerBalanceView,
    OrganizerPayoutAccountDetailView,
    OrganizerPayoutAccountListCreateView,
    OrganizerPayoutListCreateView,
    OrganizerTransactionListView,
)

urlpatterns = [
    # Organizer finance
    path("organizer/balance/", OrganizerBalanceView.as_view(), name="organizer-balance"),
    path(
        "organizer/payout-accounts/",
        OrganizerPayoutAccountListCreateView.as_view(),
        name="organizer-payout-account-list-create",
    ),
    path(
        "organizer/payout-accounts/<int:pk>/",
        OrganizerPayoutAccountDetailView.as_view(),
        name="organizer-payout-account-detail",
    ),
    path(
        "organizer/payouts/",
        OrganizerPayoutListCreateView.as_view(),
        name="organizer-payout-list-create",
    ),
    path(
        "organizer/transactions/",
        OrganizerTransactionListView.as_view(),
        name="organizer-transaction-list",
    ),
    # Admin finance
    path("admin/payouts/", AdminPayoutListView.as_view(), name="admin-payout-list"),
    path(
        "admin/payouts/<int:pk>/approve/",
        AdminPayoutApproveView.as_view(),
        name="admin-payout-approve",
    ),
    path(
        "admin/payouts/<int:pk>/reject/",
        AdminPayoutRejectView.as_view(),
        name="admin-payout-reject",
    ),
    path(
        "admin/transactions/",
        AdminTransactionListView.as_view(),
        name="admin-transaction-list",
    ),
    path(
        "admin/organizers/<int:pk>/balance/",
        AdminOrganizerBalanceView.as_view(),
        name="admin-organizer-balance",
    ),
    path(
        "admin/platform-settings/",
        AdminPlatformSettingsView.as_view(),
        name="admin-platform-settings",
    ),
]
