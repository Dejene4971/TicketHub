"""Serializers for bookings and simulated payments."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.bookings.models import Booking, BookingItem, Payment
from apps.tickets.serializers import TicketSerializer


class BookingItemInputSerializer(serializers.Serializer):
    """Requested ticket type and quantity."""

    ticket_type_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1)


class BookingCreateSerializer(serializers.Serializer):
    """Input payload for creating an online booking. Client prices/totals are ignored."""

    event_id = serializers.IntegerField(min_value=1)
    items = BookingItemInputSerializer(many=True, allow_empty=False, max_length=50)


class BookingItemSerializer(serializers.ModelSerializer):
    """Read representation of a booking line item with server-computed line_total."""

    ticket_type_name = serializers.CharField(source="ticket_type.name", read_only=True)
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = BookingItem
        fields = (
            "id",
            "ticket_type",
            "ticket_type_name",
            "quantity",
            "unit_price",
            "line_total",
        )
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    """Read representation of a payment attempt."""

    class Meta:
        model = Payment
        fields = (
            "id",
            "booking",
            "method",
            "amount",
            "status",
            "created_at",
            "completed_at",
        )
        read_only_fields = fields


class BookingListSerializer(serializers.ModelSerializer):
    """Summary representation of a booking."""

    event_title = serializers.CharField(source="event.title", read_only=True)
    items = BookingItemSerializer(many=True, read_only=True)

    class Meta:
        model = Booking
        fields = (
            "id",
            "reference",
            "event",
            "event_title",
            "attendee",
            "pos_user",
            "channel",
            "status",
            "total_amount",
            "items",
            "created_at",
            "confirmed_at",
        )
        read_only_fields = fields


class BookingDetailSerializer(BookingListSerializer):
    """Detailed booking view including payment history and issued tickets."""

    payments = PaymentSerializer(many=True, read_only=True)
    tickets = serializers.SerializerMethodField()

    class Meta(BookingListSerializer.Meta):
        fields = BookingListSerializer.Meta.fields + ("payments", "tickets")
        read_only_fields = fields

    @extend_schema_field(TicketSerializer(many=True))
    def get_tickets(self, obj: Booking) -> list[dict[str, Any]]:
        tickets = []
        for item in obj.items.all():
            tickets.extend(item.tickets.all())
        return TicketSerializer(tickets, many=True).data


class SimulatePaymentSerializer(serializers.Serializer):
    """Input payload for simulating online payment completion or failure."""

    result = serializers.ChoiceField(choices=("success", "failure"))


class SimulatePaymentResponseSerializer(serializers.Serializer):
    """Response payload for payment simulation."""

    code = serializers.CharField()
    already_processed = serializers.BooleanField()
    payment = PaymentSerializer()
    booking = BookingDetailSerializer()
