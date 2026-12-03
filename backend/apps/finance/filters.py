"""FilterSets for payout requests and financial ledger queries."""

import django_filters

from apps.finance.models import FinancialTransaction, PayoutRequest


class PayoutRequestFilter(django_filters.FilterSet):
    """Filter payout requests by status, organizer, and request date range."""

    requested_after = django_filters.DateTimeFilter(
        field_name="requested_at", lookup_expr="gte"
    )
    requested_before = django_filters.DateTimeFilter(
        field_name="requested_at", lookup_expr="lte"
    )

    class Meta:
        model = PayoutRequest
        fields = ["status", "organizer", "requested_after", "requested_before"]


class FinancialTransactionFilter(django_filters.FilterSet):
    """Filter ledger transactions by type, channel, event, and organizer."""

    class Meta:
        model = FinancialTransaction
        fields = ["type", "channel", "event", "organizer"]
