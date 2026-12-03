"""Booking, BookingItem, and Payment models for TicketHub."""

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.common.money import quantize_money


class Booking(models.Model):
    """A ticket order created online by an attendee or at a point of sale."""

    class Channel(models.TextChoices):
        ONLINE = "ONLINE", "Online"
        POS = "POS", "Point of Sale"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    reference = models.CharField(max_length=24, unique=True)
    attendee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bookings",
    )
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    channel = models.CharField(
        max_length=10,
        choices=Channel.choices,
        default=Channel.ONLINE,
    )
    pos_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="pos_bookings",
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "bookings_booking"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["attendee", "created_at"], name="idx_booking_attendee_created"),
            models.Index(fields=["event", "channel"], name="idx_booking_event_channel"),
            models.Index(fields=["status"], name="idx_booking_status"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(channel="ONLINE", attendee__isnull=False, pos_user__isnull=True)
                    | Q(channel="POS", pos_user__isnull=False)
                ),
                name="bookings_booking_channel_actor_valid",
            ),
            models.CheckConstraint(
                condition=Q(channel__in=["ONLINE", "POS"]),
                name="bookings_booking_valid_channel",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["PENDING", "CONFIRMED", "FAILED", "CANCELLED"]),
                name="bookings_booking_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(total_amount__gte=Decimal("0.00")),
                name="bookings_booking_total_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} ({self.channel} - {self.status})"


class BookingItem(models.Model):
    """Line item within a booking with a price snapshot at purchase time."""

    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="items",
    )
    ticket_type = models.ForeignKey(
        "events.TicketType",
        on_delete=models.PROTECT,
        related_name="booking_items",
    )
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "bookings_booking_item"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="bookings_item_qty_positive",
            ),
            models.CheckConstraint(
                condition=Q(unit_price__gte=Decimal("0.00")),
                name="bookings_item_unit_price_non_negative",
            ),
            models.UniqueConstraint(
                fields=["booking", "ticket_type"],
                name="bookings_item_unique_booking_ticket_type",
            ),
        ]

    @property
    def line_total(self) -> Decimal:
        return quantize_money(self.unit_price * self.quantity)

    def __str__(self) -> str:
        return f"{self.booking.reference}: {self.ticket_type.name} x{self.quantity}"


class Payment(models.Model):
    """Payment record for a booking (simulated online or POS cash)."""

    class Method(models.TextChoices):
        SIMULATED_ONLINE = "SIMULATED_ONLINE", "Simulated Online"
        CASH = "CASH", "Cash"

    class Status(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    method = models.CharField(max_length=20, choices=Method.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.INITIATED,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "bookings_payment"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(method__in=["SIMULATED_ONLINE", "CASH"]),
                name="bookings_payment_valid_method",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["INITIATED", "SUCCESS", "FAILED"]),
                name="bookings_payment_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(amount__gte=Decimal("0.00")),
                name="bookings_payment_amount_non_negative",
            ),
            models.UniqueConstraint(
                fields=["booking"],
                condition=Q(status="SUCCESS"),
                name="bookings_payment_one_success_per_booking",
            ),
            models.UniqueConstraint(
                fields=["booking"],
                condition=Q(status="INITIATED"),
                name="bookings_payment_one_initiated_per_booking",
            ),
        ]

    def __str__(self) -> str:
        return f"Payment #{self.id} for {self.booking.reference} ({self.status})"
