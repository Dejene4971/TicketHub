"""Electronic Ticket model for TicketHub."""

from django.conf import settings
from django.db import models
from django.db.models import Q


class Ticket(models.Model):
    """
    Electronic ticket issued only after confirmed online payment or POS cash sale.

    `event` is denormalized alongside `booking_item` to support direct, indexed
    event-scoped queries and atomic scanner validation without deep joins.
    """

    class Status(models.TextChoices):
        VALID = "VALID", "Valid"
        USED = "USED", "Used"
        CANCELLED = "CANCELLED", "Cancelled"

    booking_item = models.ForeignKey(
        "bookings.BookingItem",
        on_delete=models.PROTECT,
        related_name="tickets",
    )
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.PROTECT,
        related_name="tickets",
    )
    ticket_number = models.CharField(max_length=32, unique=True)
    qr_token = models.CharField(max_length=64, unique=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.VALID,
    )
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tickets_ticket"
        ordering = ["-issued_at", "id"]
        indexes = [
            models.Index(fields=["qr_token"], name="idx_ticket_qr_token"),
            models.Index(fields=["ticket_number"], name="idx_ticket_number"),
            models.Index(fields=["event", "status"], name="idx_ticket_event_status"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["VALID", "USED", "CANCELLED"]),
                name="tickets_ticket_valid_status",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.ticket_number} ({self.status})"


class CheckIn(models.Model):
    """
    Entrance attendance record.

    OneToOneField on Ticket enforces at most one check-in per ticket at the DB level.
    """

    ticket = models.OneToOneField(
        Ticket,
        on_delete=models.PROTECT,
        related_name="check_in",
    )
    scanner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="check_ins",
    )
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.PROTECT,
        related_name="check_ins",
    )
    checked_in_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tickets_check_in"
        ordering = ["-checked_in_at"]
        indexes = [
            models.Index(fields=["event", "checked_in_at"], name="idx_checkin_event_time"),
        ]

    def __str__(self) -> str:
        return f"CheckIn {self.ticket.ticket_number} at {self.checked_in_at}"
