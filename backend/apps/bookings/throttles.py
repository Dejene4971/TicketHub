"""Rate-limiting throttles for booking creation."""

from rest_framework.throttling import UserRateThrottle


class BookingCreateRateThrottle(UserRateThrottle):
    """Limits burst booking creation to mitigate inventory reservation DoS."""

    scope = "booking_create"
