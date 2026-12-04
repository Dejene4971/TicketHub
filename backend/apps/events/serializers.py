"""Serializers for events and ticket types."""

from decimal import Decimal
from typing import Any

from django.conf import settings
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from apps.events.models import Event, TicketType


class TicketTypeSerializer(serializers.ModelSerializer):
    """Read representation of a ticket type with computed availability."""

    remaining = serializers.IntegerField(read_only=True)
    is_on_sale = serializers.BooleanField(read_only=True)
    sale_status = serializers.CharField(read_only=True)

    class Meta:
        model = TicketType
        fields = (
            "id",
            "event",
            "name",
            "price",
            "total_quantity",
            "sold_quantity",
            "remaining",
            "sale_start",
            "sale_end",
            "max_per_purchase",
            "is_on_sale",
            "sale_status",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class TicketTypeWriteSerializer(serializers.Serializer):
    """Input serializer for creating or updating a ticket type."""

    name = serializers.CharField(max_length=120)
    price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.00"))
    total_quantity = serializers.IntegerField(min_value=1)
    sale_start = serializers.DateTimeField()
    sale_end = serializers.DateTimeField()
    max_per_purchase = serializers.IntegerField(min_value=1)


class TicketTypePatchSerializer(serializers.Serializer):
    """Partial update serializer for a ticket type."""

    name = serializers.CharField(max_length=120, required=False)
    price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.00"), required=False
    )
    total_quantity = serializers.IntegerField(min_value=1, required=False)
    sale_start = serializers.DateTimeField(required=False)
    sale_end = serializers.DateTimeField(required=False)
    max_per_purchase = serializers.IntegerField(min_value=1, required=False)


class EventListSerializer(serializers.ModelSerializer):
    """Event summary with organizer name and ticket availability metrics."""

    organizer_id = serializers.IntegerField(source="organizer.id", read_only=True)
    organizer_name = serializers.CharField(
        source="organizer.organization_name", read_only=True
    )
    total_remaining = serializers.SerializerMethodField()
    min_price = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = (
            "id",
            "organizer_id",
            "organizer_name",
            "title",
            "description",
            "category",
            "venue",
            "starts_at",
            "ends_at",
            "image",
            "status",
            "total_remaining",
            "min_price",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.INT)
    def get_total_remaining(self, obj: Event) -> int:
        annotated = getattr(obj, "total_remaining", None)
        if annotated is not None:
            return int(annotated)
        return sum(tt.remaining for tt in obj.ticket_types.all())

    @extend_schema_field(OpenApiTypes.DECIMAL)
    def get_min_price(self, obj: Event) -> str | None:
        if hasattr(obj, "min_price"):
            val = getattr(obj, "min_price")
            return f"{val:.2f}" if val is not None else None
        prices = [tt.price for tt in obj.ticket_types.all()]
        if not prices:
            return None
        return f"{min(prices):.2f}"


class EventDetailSerializer(EventListSerializer):
    """Detailed event representation including nested ticket types."""

    ticket_types = TicketTypeSerializer(many=True, read_only=True)

    class Meta(EventListSerializer.Meta):
        fields = EventListSerializer.Meta.fields + ("ticket_types",)
        read_only_fields = fields


class EventWriteSerializer(serializers.ModelSerializer):
    """Input serializer for creating or updating an event."""

    class Meta:
        model = Event
        fields = (
            "title",
            "description",
            "category",
            "venue",
            "starts_at",
            "ends_at",
            "image",
        )

    def validate_image(self, value: Any) -> Any:
        if value is None:
            return None
        max_bytes = getattr(settings, "MAX_IMAGE_UPLOAD_SIZE_BYTES", 5 * 1024 * 1024)
        if value.size > max_bytes:
            raise serializers.ValidationError(
                f"Image file size must not exceed {max_bytes // (1024 * 1024)} MB."
            )
        content_type = getattr(value, "content_type", None)
        allowed = getattr(
            settings,
            "ALLOWED_IMAGE_CONTENT_TYPES",
            {"image/jpeg", "image/png", "image/webp"},
        )
        if content_type and content_type not in allowed:
            raise serializers.ValidationError(
                "Unsupported image format. Allowed types: JPEG, PNG, WEBP."
            )
        allowed_formats = getattr(
            settings, "ALLOWED_IMAGE_FORMATS", {"JPEG", "PNG", "WEBP"}
        )
        try:
            value.seek(0)
            with Image.open(value) as img:
                img_format = img.format
            value.seek(0)
        except (UnidentifiedImageError, OSError) as exc:
            raise serializers.ValidationError("Invalid image file.") from exc
        if img_format not in allowed_formats:
            raise serializers.ValidationError(
                "Unsupported image format. Allowed formats: JPEG, PNG, WEBP."
            )
        return value
