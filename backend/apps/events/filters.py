"""FilterSets for event listing endpoints."""

import django_filters

from apps.events.models import Event


class EventFilter(django_filters.FilterSet):
    """Filter events by category, status, organizer, and start date range."""

    starts_after = django_filters.DateTimeFilter(field_name="starts_at", lookup_expr="gte")
    starts_before = django_filters.DateTimeFilter(field_name="starts_at", lookup_expr="lte")

    class Meta:
        model = Event
        fields = ["category", "status", "organizer", "starts_after", "starts_before"]
