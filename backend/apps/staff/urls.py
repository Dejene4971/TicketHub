"""URL routing for organizer staff management, event stats, and POS operations."""

from django.urls import path

from apps.staff.views import (
    OrganizerEventStatsView,
    OrganizerPOSAssignEventsView,
    OrganizerPOSDetailView,
    OrganizerPOSListCreateView,
    OrganizerScannerAssignEventsView,
    OrganizerScannerDetailView,
    OrganizerScannerListCreateView,
    POSEventListView,
    POSSaleListCreateView,
)

urlpatterns = [
    # Organizer staff management
    path(
        "organizer/pos-accounts/",
        OrganizerPOSListCreateView.as_view(),
        name="organizer-pos-list-create",
    ),
    path(
        "organizer/pos-accounts/<int:pk>/",
        OrganizerPOSDetailView.as_view(),
        name="organizer-pos-detail",
    ),
    path(
        "organizer/pos-accounts/<int:pk>/events/",
        OrganizerPOSAssignEventsView.as_view(),
        name="organizer-pos-assign-events",
    ),
    path(
        "organizer/scanner-accounts/",
        OrganizerScannerListCreateView.as_view(),
        name="organizer-scanner-list-create",
    ),
    path(
        "organizer/scanner-accounts/<int:pk>/",
        OrganizerScannerDetailView.as_view(),
        name="organizer-scanner-detail",
    ),
    path(
        "organizer/scanner-accounts/<int:pk>/events/",
        OrganizerScannerAssignEventsView.as_view(),
        name="organizer-scanner-assign-events",
    ),
    path(
        "organizer/events/<int:pk>/stats/",
        OrganizerEventStatsView.as_view(),
        name="organizer-event-stats",
    ),
    # POS operations
    path("pos/events/", POSEventListView.as_view(), name="pos-event-list"),
    path("pos/sales/", POSSaleListCreateView.as_view(), name="pos-sale-list-create"),
]
