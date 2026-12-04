"""Event and TicketType models for TicketHub."""

import os
import uuid
from decimal import Decimal

from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.accounts.models import OrganizerProfile


def _event_image_upload_path(_instance: "Event", filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        ext = ".png"
    return f"events/{uuid.uuid4().hex}{ext}"


class Event(models.Model):
    """An event managed by an approved organizer."""

    class Category(models.TextChoices):
        CONCERT = "CONCERT", "Concert"
        CONFERENCE = "CONFERENCE", "Conference"
        WORKSHOP = "WORKSHOP", "Workshop"
        SPORTS = "SPORTS", "Sports"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        CANCELLED = "CANCELLED", "Cancelled"

    organizer = models.ForeignKey(
        OrganizerProfile,
        on_delete=models.PROTECT,
        related_name="events",
    )
    title = models.CharField(max_length=255)
    description = models.TextField()
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.OTHER,
    )
    venue = models.CharField(max_length=255)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    image = models.ImageField(upload_to=_event_image_upload_path, null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "events_event"
        ordering = ["starts_at", "-created_at"]
        indexes = [
            models.Index(fields=["status", "starts_at"], name="idx_event_status_starts"),
            models.Index(fields=["category"], name="idx_event_category"),
            models.Index(fields=["organizer"], name="idx_event_organizer"),
            models.Index(fields=["title"], name="idx_event_title"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")),
                name="events_event_ends_after_starts",
            ),
            models.CheckConstraint(
                condition=Q(
                    category__in=["CONCERT", "CONFERENCE", "WORKSHOP", "SPORTS", "OTHER"]
                ),
                name="events_event_valid_category",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["DRAFT", "PUBLISHED", "CANCELLED"]),
                name="events_event_valid_status",
            ),
        ]

    @property
    def has_ended(self) -> bool:
        return timezone.now() >= self.ends_at

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"


class TicketType(models.Model):
    """
    A purchasable ticket tier for an event (e.g., Regular, VIP).

    Uses CASCADE on Event so empty draft events can be cleaned up before sales;
    BookingItem/Ticket models (Phase 3) use PROTECT to prevent deleting any event
    or ticket type with existing orders.
    """

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="ticket_types",
    )
    name = models.CharField(max_length=120)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    total_quantity = models.PositiveIntegerField()
    sold_quantity = models.PositiveIntegerField(default=0)
    sale_start = models.DateTimeField()
    sale_end = models.DateTimeField()
    max_per_purchase = models.PositiveIntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "events_ticket_type"
        ordering = ["price", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gte=Decimal("0.00")),
                name="events_tt_price_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(total_quantity__gt=0),
                name="events_tt_total_qty_positive",
            ),
            models.CheckConstraint(
                condition=Q(sold_quantity__gte=0),
                name="events_tt_sold_qty_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(sold_quantity__lte=F("total_quantity")),
                name="events_tt_sold_lte_total",
            ),
            models.CheckConstraint(
                condition=Q(sale_end__gt=F("sale_start")),
                name="events_tt_sale_end_after_start",
            ),
            models.CheckConstraint(
                condition=Q(
                    max_per_purchase__gte=1,
                    max_per_purchase__lte=F("total_quantity"),
                ),
                name="events_tt_max_per_purchase_valid",
            ),
            models.UniqueConstraint(
                fields=["event", "name"],
                name="events_tt_unique_event_name",
            ),
        ]

    @property
    def remaining(self) -> int:
        return self.total_quantity - self.sold_quantity

    def get_sale_status(self, now=None) -> str:
        """Compute current ticket availability state from event and sale window."""
        current = now or timezone.now()
        if self.event.status == Event.Status.CANCELLED:
            return "EVENT_CANCELLED"
        if self.event.status != Event.Status.PUBLISHED:
            return "EVENT_NOT_PUBLISHED"
        if current >= self.event.ends_at:
            return "EVENT_ENDED"
        if self.remaining <= 0:
            return "SOLD_OUT"
        if current < self.sale_start:
            return "UPCOMING"
        if current > self.sale_end:
            return "ENDED"
        return "ON_SALE"

    @property
    def sale_status(self) -> str:
        return self.get_sale_status()

    @property
    def is_on_sale(self) -> bool:
        return self.get_sale_status() == "ON_SALE"

    def __str__(self) -> str:
        return f"{self.event.title} - {self.name}"
