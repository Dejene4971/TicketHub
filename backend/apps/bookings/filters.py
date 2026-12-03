"""FilterSets for bookings."""

import django_filters

from apps.bookings.models import Booking


class BookingFilter(django_filters.FilterSet):
    """Filter bookings by status, channel, and event."""

    class Meta:
        model = Booking
        fields = ["status", "channel", "event"]
