"""FilterSets for electronic tickets."""

import django_filters

from apps.tickets.models import Ticket


class TicketFilter(django_filters.FilterSet):
    """Filter tickets by event and status."""

    class Meta:
        model = Ticket
        fields = ["event", "status"]
