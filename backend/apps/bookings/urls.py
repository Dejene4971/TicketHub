"""URL routing for bookings and simulated payments."""

from django.urls import path

from apps.bookings.views import (
    BookingDetailView,
    BookingListCreateView,
    InitiatePaymentView,
    SimulatePaymentView,
)

urlpatterns = [
    path("bookings/", BookingListCreateView.as_view(), name="booking-list-create"),
    path("bookings/<int:pk>/", BookingDetailView.as_view(), name="booking-detail"),
    path(
        "bookings/<int:pk>/payments/",
        InitiatePaymentView.as_view(),
        name="booking-initiate-payment",
    ),
    path(
        "payments/<int:pk>/simulate/",
        SimulatePaymentView.as_view(),
        name="payment-simulate",
    ),
]
