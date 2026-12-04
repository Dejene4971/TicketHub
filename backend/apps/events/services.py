"""Business logic services for events and ticket types."""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import F, IntegerField, Min, Q, QuerySet, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.accounts.models import OrganizerProfile, User
from apps.common.exceptions import (
    ConflictError,
    NotFoundDomainError,
    ValidationDomainError,
)
from apps.common.money import quantize_money
from apps.events.models import Event, TicketType


def annotate_event_availability(queryset: QuerySet[Event]) -> QuerySet[Event]:
    """Annotate events with total remaining tickets and minimum ticket price."""
    return queryset.annotate(
        total_remaining=Coalesce(
            Sum(F("ticket_types__total_quantity") - F("ticket_types__sold_quantity")),
            0,
            output_field=IntegerField(),
        ),
        min_price=Min("ticket_types__price"),
    )


def get_visible_events_queryset(
    user: Any,
    *,
    scope: str | None = None,
) -> QuerySet[Event]:
    """
    Return the base Event queryset scoped to what the user is allowed to list.

    - Anonymous / Attendee / POS / Scanner: PUBLISHED events only.
    - Approved/any Organizer with scope='mine': own events across all statuses.
    - Admin: all events across all organizers and statuses.
    """
    qs = annotate_event_availability(Event.objects.select_related("organizer__user"))

    if user and user.is_authenticated and user.is_active:
        if user.role == User.Role.ADMIN:
            return qs
        if user.role == User.Role.ORGANIZER and scope == "mine":
            profile = getattr(user, "organizer_profile", None)
            if profile is not None:
                return qs.filter(organizer=profile)

    return qs.filter(status=Event.Status.PUBLISHED)


def get_detail_visible_events_queryset(user: Any) -> QuerySet[Event]:
    """
    Return events visible on detail/ticket-type reads:
    PUBLISHED for everyone, plus own drafts/cancelled for owner, or all for Admin.
    """
    qs = annotate_event_availability(
        Event.objects.select_related("organizer__user").prefetch_related("ticket_types")
    )
    if user and user.is_authenticated and user.is_active:
        if user.role == User.Role.ADMIN:
            return qs
        if user.role == User.Role.ORGANIZER:
            profile = getattr(user, "organizer_profile", None)
            if profile is not None:
                return qs.filter(
                    Q(status=Event.Status.PUBLISHED) | Q(organizer=profile)
                )
    return qs.filter(status=Event.Status.PUBLISHED)


@transaction.atomic
def create_event(*, organizer: OrganizerProfile, **data: Any) -> Event:
    """Create a new event in DRAFT status owned by the given organizer."""
    starts_at = data["starts_at"]
    ends_at = data["ends_at"]
    if ends_at <= starts_at:
        raise ValidationDomainError(
            "Validation failed.",
            details={"ends_at": ["End date/time must be after start date/time."]},
        )

    return Event.objects.create(
        organizer=organizer,
        title=data["title"].strip(),
        description=data["description"].strip(),
        category=data["category"],
        venue=data["venue"].strip(),
        starts_at=starts_at,
        ends_at=ends_at,
        image=data.get("image"),
        status=Event.Status.DRAFT,
    )


@transaction.atomic
def update_event(
    *,
    event_id: int,
    organizer: OrganizerProfile,
    **data: Any,
) -> Event:
    """Update an organizer's event. Blocks edits to cancelled or ended events."""
    event = (
        Event.objects.select_for_update()
        .select_related("organizer__user")
        .filter(pk=event_id, organizer=organizer)
        .first()
    )
    if event is None:
        raise NotFoundDomainError("Event not found.")
    if event.status == Event.Status.CANCELLED:
        raise ConflictError(
            "Cancelled events cannot be updated.",
            code="EVENT_CANCELLED",
        )
    if event.has_ended:
        raise ConflictError(
            "Ended events cannot be updated.",
            code="EVENT_ENDED",
        )

    new_starts_at = data.get("starts_at", event.starts_at)
    new_ends_at = data.get("ends_at", event.ends_at)
    if new_ends_at <= new_starts_at:
        raise ValidationDomainError(
            "Validation failed.",
            details={"ends_at": ["End date/time must be after start date/time."]},
        )

    editable_fields = ("title", "description", "category", "venue", "starts_at", "ends_at", "image")
    for field in editable_fields:
        if field in data:
            val = data[field]
            if isinstance(val, str):
                val = val.strip()
            setattr(event, field, val)

    event.save()
    return event


@transaction.atomic
def publish_event(*, event_id: int, organizer: OrganizerProfile) -> Event:
    """Publish a DRAFT event after verifying it has at least one ticket type."""
    event = (
        Event.objects.select_for_update()
        .select_related("organizer__user")
        .filter(pk=event_id, organizer=organizer)
        .first()
    )
    if event is None:
        raise NotFoundDomainError("Event not found.")
    if event.status != Event.Status.DRAFT:
        raise ConflictError(
            "Only draft events can be published.",
            code="INVALID_STATUS_TRANSITION",
        )
    if event.has_ended:
        raise ValidationDomainError(
            "Cannot publish an event that has already ended.",
            code="EVENT_ENDED",
        )
    if not event.ticket_types.exists():
        raise ValidationDomainError(
            "At least one ticket type is required before publishing an event.",
            code="NO_TICKET_TYPES",
        )

    event.status = Event.Status.PUBLISHED
    event.save(update_fields=["status", "updated_at"])
    return event


@transaction.atomic
def cancel_event(*, event_id: int, organizer: OrganizerProfile) -> Event:
    """
    Cancel an organizer's event.

    Existing tickets remain stored in the database and will be rejected at
    check-in with EVENT_CANCELLED; new bookings and POS sales are blocked.
    """
    event = (
        Event.objects.select_for_update()
        .select_related("organizer__user")
        .filter(pk=event_id, organizer=organizer)
        .first()
    )
    if event is None:
        raise NotFoundDomainError("Event not found.")
    if event.status == Event.Status.CANCELLED:
        raise ConflictError(
            "Event is already cancelled.",
            code="ALREADY_CANCELLED",
        )

    event.status = Event.Status.CANCELLED
    event.save(update_fields=["status", "updated_at"])
    return event


def _validate_ticket_type_fields(
    *,
    event: Event,
    name: str,
    price: Decimal,
    total_quantity: int,
    sold_quantity: int,
    sale_start: Any,
    sale_end: Any,
    max_per_purchase: int,
    exclude_pk: int | None = None,
) -> None:
    errors: dict[str, list[str]] = {}
    if price < Decimal("0.00"):
        errors["price"] = ["Price must be greater than or equal to 0.00."]
    if total_quantity <= 0:
        errors["total_quantity"] = ["Total quantity must be greater than 0."]
    elif total_quantity < sold_quantity:
        errors["total_quantity"] = [
            f"Total quantity cannot be less than sold quantity ({sold_quantity})."
        ]
    if sale_end <= sale_start:
        errors["sale_end"] = ["Sale end must be after sale start."]
    if max_per_purchase < 1:
        errors["max_per_purchase"] = ["Maximum per purchase must be at least 1."]
    elif total_quantity > 0 and max_per_purchase > total_quantity:
        errors["max_per_purchase"] = [
            "Maximum per purchase cannot exceed total quantity."
        ]

    dup_qs = TicketType.objects.filter(event=event, name__iexact=name.strip())
    if exclude_pk is not None:
        dup_qs = dup_qs.exclude(pk=exclude_pk)
    if dup_qs.exists():
        errors["name"] = ["A ticket type with this name already exists for this event."]

    if errors:
        raise ValidationDomainError("Validation failed.", details=errors)


@transaction.atomic
def create_ticket_type(
    *,
    event_id: int,
    organizer: OrganizerProfile,
    **data: Any,
) -> TicketType:
    """Create a ticket type for an event owned by the organizer."""
    event = (
        Event.objects.select_for_update()
        .filter(pk=event_id, organizer=organizer)
        .first()
    )
    if event is None:
        raise NotFoundDomainError("Event not found.")
    if event.status == Event.Status.CANCELLED:
        raise ConflictError(
            "Cannot add ticket types to a cancelled event.",
            code="EVENT_CANCELLED",
        )
    if event.has_ended:
        raise ConflictError(
            "Cannot add ticket types to an ended event.",
            code="EVENT_ENDED",
        )

    name = data["name"].strip()
    price = quantize_money(data["price"])
    total_quantity = data["total_quantity"]
    sale_start = data["sale_start"]
    sale_end = data["sale_end"]
    max_per_purchase = data["max_per_purchase"]

    _validate_ticket_type_fields(
        event=event,
        name=name,
        price=price,
        total_quantity=total_quantity,
        sold_quantity=0,
        sale_start=sale_start,
        sale_end=sale_end,
        max_per_purchase=max_per_purchase,
    )

    return TicketType.objects.create(
        event=event,
        name=name,
        price=price,
        total_quantity=total_quantity,
        sold_quantity=0,
        sale_start=sale_start,
        sale_end=sale_end,
        max_per_purchase=max_per_purchase,
    )


@transaction.atomic
def update_ticket_type(
    *,
    event_id: int,
    ticket_type_id: int,
    organizer: OrganizerProfile,
    **data: Any,
) -> TicketType:
    """Update a ticket type owned by the organizer without altering historical sales."""
    ticket_type = (
        TicketType.objects.select_for_update(of=("self",))
        .select_related("event")
        .filter(pk=ticket_type_id, event_id=event_id, event__organizer=organizer)
        .first()
    )
    if ticket_type is None:
        raise NotFoundDomainError("Ticket type not found.")

    event = ticket_type.event
    if event.status == Event.Status.CANCELLED:
        raise ConflictError(
            "Cannot modify ticket types of a cancelled event.",
            code="EVENT_CANCELLED",
        )
    if event.has_ended:
        raise ConflictError(
            "Cannot modify ticket types of an ended event.",
            code="EVENT_ENDED",
        )

    new_name = data.get("name", ticket_type.name).strip()
    new_price = quantize_money(data.get("price", ticket_type.price))
    new_total_quantity = data.get("total_quantity", ticket_type.total_quantity)
    new_sale_start = data.get("sale_start", ticket_type.sale_start)
    new_sale_end = data.get("sale_end", ticket_type.sale_end)
    new_max_per_purchase = data.get("max_per_purchase", ticket_type.max_per_purchase)

    _validate_ticket_type_fields(
        event=event,
        name=new_name,
        price=new_price,
        total_quantity=new_total_quantity,
        sold_quantity=ticket_type.sold_quantity,
        sale_start=new_sale_start,
        sale_end=new_sale_end,
        max_per_purchase=new_max_per_purchase,
        exclude_pk=ticket_type.pk,
    )

    ticket_type.name = new_name
    ticket_type.price = new_price
    ticket_type.total_quantity = new_total_quantity
    ticket_type.sale_start = new_sale_start
    ticket_type.sale_end = new_sale_end
    ticket_type.max_per_purchase = new_max_per_purchase
    ticket_type.save()
    return ticket_type


@transaction.atomic
def delete_ticket_type(
    *,
    event_id: int,
    ticket_type_id: int,
    organizer: OrganizerProfile,
) -> None:
    """Delete a ticket type only if no tickets have been sold."""
    ticket_type = (
        TicketType.objects.select_for_update(of=("self",))
        .select_related("event")
        .filter(pk=ticket_type_id, event_id=event_id, event__organizer=organizer)
        .first()
    )
    if ticket_type is None:
        raise NotFoundDomainError("Ticket type not found.")
    if ticket_type.sold_quantity > 0:
        raise ConflictError(
            "Cannot delete a ticket type that already has ticket sales.",
            code="TICKET_TYPE_HAS_SALES",
        )
    ticket_type.delete()
