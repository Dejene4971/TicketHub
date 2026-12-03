"""Serializers for electronic tickets."""

from rest_framework import serializers

from apps.tickets.models import Ticket


class TicketSerializer(serializers.ModelSerializer):
    """Electronic ticket summary containing event, type, booking reference, and token."""

    event_title = serializers.CharField(source="event.title", read_only=True)
    event_venue = serializers.CharField(source="event.venue", read_only=True)
    event_starts_at = serializers.DateTimeField(source="event.starts_at", read_only=True)
    event_ends_at = serializers.DateTimeField(source="event.ends_at", read_only=True)
    ticket_type_name = serializers.CharField(
        source="booking_item.ticket_type.name", read_only=True
    )
    booking_reference = serializers.CharField(
        source="booking_item.booking.reference", read_only=True
    )

    class Meta:
        model = Ticket
        fields = (
            "id",
            "ticket_number",
            "qr_token",
            "status",
            "issued_at",
            "event",
            "event_title",
            "event_venue",
            "event_starts_at",
            "event_ends_at",
            "ticket_type_name",
            "booking_reference",
        )
        read_only_fields = fields
