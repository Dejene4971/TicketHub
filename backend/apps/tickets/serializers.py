"""Serializers for electronic tickets."""

from rest_framework import serializers

from apps.events.models import Event
from apps.tickets.models import CheckIn, Ticket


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


class TicketValidateRequestSerializer(serializers.Serializer):
    """Input payload for validating/checking in a ticket by QR token or ticket number."""

    ticket_identifier = serializers.CharField(max_length=128)
    event_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class TicketValidateResponseSerializer(serializers.Serializer):
    """Structured response for ticket validation."""

    result = serializers.CharField()
    message = serializers.CharField()
    ticket = serializers.DictField(allow_null=True)
    check_in = serializers.DictField(allow_null=True, required=False)


class ScannerEventSerializer(serializers.ModelSerializer):
    """Event view for scanners with attendance counts and NO financial/price data."""

    total_tickets_sold = serializers.IntegerField(read_only=True)
    checked_in_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Event
        fields = (
            "id",
            "title",
            "venue",
            "starts_at",
            "ends_at",
            "status",
            "total_tickets_sold",
            "checked_in_count",
        )
        read_only_fields = fields


class CheckInRecordSerializer(serializers.ModelSerializer):
    """Attendance check-in record."""

    ticket_number = serializers.CharField(source="ticket.ticket_number", read_only=True)
    ticket_type = serializers.CharField(
        source="ticket.booking_item.ticket_type.name", read_only=True
    )
    scanner_email = serializers.EmailField(source="scanner.email", read_only=True)
    scanner_name = serializers.CharField(source="scanner.full_name", read_only=True)

    class Meta:
        model = CheckIn
        fields = (
            "id",
            "ticket_number",
            "ticket_type",
            "scanner_email",
            "scanner_name",
            "checked_in_at",
        )
        read_only_fields = fields


class EventAttendanceResponseSerializer(serializers.Serializer):
    """Attendance summary and check-in list for an event."""

    event = serializers.DictField()
    summary = serializers.DictField()
    check_ins = CheckInRecordSerializer(many=True)
