"""URL routing for electronic tickets."""

from django.urls import path

from apps.tickets.views import (
    TicketDetailView,
    TicketDownloadPDFView,
    TicketListView,
    TicketQRImageView,
)

urlpatterns = [
    path("tickets/", TicketListView.as_view(), name="ticket-list"),
    path("tickets/<int:pk>/", TicketDetailView.as_view(), name="ticket-detail"),
    path("tickets/<int:pk>/qr/", TicketQRImageView.as_view(), name="ticket-qr"),
    path("tickets/<int:pk>/download/", TicketDownloadPDFView.as_view(), name="ticket-download"),
]
