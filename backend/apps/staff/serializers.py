"""Serializers for organizer staff accounts, assignments, POS sales, and event stats."""

from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import User
from apps.bookings.serializers import BookingDetailSerializer, BookingItemInputSerializer
from apps.events.models import Event
from apps.events.serializers import TicketTypeSerializer
from apps.staff.models import POSAccount, ScannerAccount


class AssignedEventBriefSerializer(serializers.ModelSerializer):
    """Minimal event summary for staff assignments."""

    class Meta:
        model = Event
        fields = ("id", "title", "venue", "starts_at", "ends_at", "status")
        read_only_fields = fields


class StaffAccountSerializer(serializers.Serializer):
    """Read serializer for POSAccount and ScannerAccount."""

    id = serializers.IntegerField(read_only=True)
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    assigned_events = serializers.SerializerMethodField()

    @extend_schema_field(AssignedEventBriefSerializer(many=True))
    def get_assigned_events(self, obj: POSAccount | ScannerAccount) -> list[dict[str, Any]]:
        events = [assignment.event for assignment in obj.assignments.all()]
        return AssignedEventBriefSerializer(events, many=True).data


class StaffAccountCreateSerializer(serializers.Serializer):
    """Input serializer for creating a POS or Scanner staff account."""

    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    full_name = serializers.CharField(max_length=255)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class StaffAccountUpdateSerializer(serializers.Serializer):
    """Input serializer for updating staff status, name, phone, or resetting password."""

    full_name = serializers.CharField(max_length=255, required=False)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)
    password = serializers.CharField(
        write_only=True, min_length=8, required=False, style={"input_type": "password"}
    )

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class StaffEventAssignmentSerializer(serializers.Serializer):
    """Input serializer for setting assigned events of a POS or Scanner account."""

    event_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=True,
    )


class POSEventSerializer(serializers.ModelSerializer):
    """Published assigned event with ticket types and prices for POS selling."""

    ticket_types = TicketTypeSerializer(many=True, read_only=True)

    class Meta:
        model = Event
        fields = (
            "id",
            "title",
            "category",
            "venue",
            "starts_at",
            "ends_at",
            "status",
            "ticket_types",
        )
        read_only_fields = fields


class POSSaleCreateSerializer(serializers.Serializer):
    """Input payload for recording a POS cash sale."""

    event_id = serializers.IntegerField(min_value=1)
    items = BookingItemInputSerializer(many=True, allow_empty=False, max_length=50)


class POSSaleSerializer(BookingDetailSerializer):
    """Detailed POS sale representation including pos_user_email."""

    pos_user_email = serializers.EmailField(source="pos_user.email", read_only=True)

    class Meta(BookingDetailSerializer.Meta):
        fields = BookingDetailSerializer.Meta.fields + ("pos_user_email",)
        read_only_fields = fields


class TicketTypeStatSerializer(serializers.Serializer):
    ticket_type_id = serializers.IntegerField()
    name = serializers.CharField()
    total_quantity = serializers.IntegerField()
    remaining = serializers.IntegerField()
    online_sold = serializers.IntegerField()
    pos_sold = serializers.IntegerField()
    total_sold = serializers.IntegerField()
    checked_in_count = serializers.IntegerField()


class OrganizerEventStatsSerializer(serializers.Serializer):
    event_id = serializers.IntegerField()
    event_title = serializers.CharField()
    event_status = serializers.CharField()
    total_capacity = serializers.IntegerField()
    total_remaining = serializers.IntegerField()
    total_sold = serializers.IntegerField()
    online_sold = serializers.IntegerField()
    pos_sold = serializers.IntegerField()
    checked_in_count = serializers.IntegerField()
    by_ticket_type = TicketTypeStatSerializer(many=True)
