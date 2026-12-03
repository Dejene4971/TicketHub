"""URL routing for electronic tickets, scanner validation, and attendance."""

from django.urls import path

from apps.tickets.views import (
    EventAttendanceView,
    ScannerEventListView,
    TicketDetailView,
    TicketDownloadPDFView,
    TicketListView,
    TicketQRImageView,
    TicketValidateView,
)

urlpatterns = [
    path("tickets/", TicketListView.as_view(), name="ticket-list"),
    path("tickets/validate/", TicketValidateView.as_view(), name="ticket-validate"),
    path("tickets/<int:pk>/", TicketDetailView.as_view(), name="ticket-detail"),
    path("tickets/<int:pk>/qr/", TicketQRImageView.as_view(), name="ticket-qr"),
    path("tickets/<int:pk>/download/", TicketDownloadPDFView.as_view(), name="ticket-download"),
    path("scanner/events/", ScannerEventListView.as_view(), name="scanner-event-list"),
    path(
        "scanner/events/<int:pk>/attendance/",
        EventAttendanceView.as_view(),
        name="scanner-event-attendance",
    ),
]
