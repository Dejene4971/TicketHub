"""Inventory-safe booking and simulated payment services."""

from datetime import timedelta
from decimal import Decimal
import secrets
from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.bookings.models import Booking, BookingItem, Payment
from apps.common.exceptions import (
    ConflictError,
    NotFoundDomainError,
    ValidationDomainError,
)
from apps.common.money import ZERO_MONEY, quantize_money
from apps.events.models import Event, TicketType
from apps.finance.services import record_sale_for_booking
from apps.tickets.services import issue_tickets_for_booking


def _generate_booking_reference() -> str:
    return f"BK-{secrets.token_hex(4).upper()}"


def get_scoped_bookings_queryset(user: Any) -> QuerySet[Booking]:
    """
    Scope Booking queryset by role:
    - ADMIN: all bookings
    - ORGANIZER: bookings for events owned by the organizer
    - ATTENDEE: own bookings only
    - Others: empty queryset
    """
    base_qs = Booking.objects.select_related(
        "event", "event__organizer", "attendee", "pos_user"
    ).prefetch_related(
        "items",
        "items__ticket_type",
        "items__tickets",
        "payments",
    )
    if not (user and user.is_authenticated and user.is_active):
        return base_qs.none()

    if user.role == User.Role.ADMIN:
        return base_qs
    if user.role == User.Role.ORGANIZER:
        profile = getattr(user, "organizer_profile", None)
        if profile is None:
            return base_qs.none()
        return base_qs.filter(event__organizer=profile)
    if user.role == User.Role.ATTENDEE:
        return base_qs.filter(attendee=user)
    return base_qs.none()


def reserve_inventory_and_prepare_items(
    *,
    event: Event,
    items: list[dict[str, int]],
) -> tuple[list[tuple[TicketType, int, Decimal]], Decimal]:
    """
    Validate event & ticket types under row locks, reserve inventory, and compute total.

    Locks TicketType rows in ascending ID order to avoid deadlocks across concurrent
    online and POS purchases. Must be called inside transaction.atomic().
    """
    if not items:
        raise ValidationDomainError(
            "Validation failed.",
            details={"items": ["At least one ticket item is required."]},
        )

    now = timezone.now()
    if event.status == Event.Status.CANCELLED:
        raise ConflictError("This event has been cancelled.", code="EVENT_CANCELLED")
    if event.status != Event.Status.PUBLISHED:
        raise ValidationDomainError(
            "Tickets can only be purchased for published events.",
            code="EVENT_NOT_PUBLISHED",
        )
    if now >= event.ends_at:
        raise ConflictError("This event has already ended.", code="EVENT_ENDED")

    requested_ids = sorted(item["ticket_type_id"] for item in items)
    if len(set(requested_ids)) != len(requested_ids):
        raise ValidationDomainError(
            "Validation failed.",
            details={"items": ["Duplicate ticket types in the same request are not allowed."]},
        )

    locked_types = {
        tt.id: tt
        for tt in TicketType.objects.select_for_update()
        .filter(id__in=requested_ids, event=event)
        .order_by("id")
    }
    if len(locked_types) != len(requested_ids):
        raise ValidationDomainError(
            "Validation failed.",
            details={"items": ["One or more ticket types do not belong to this event."]},
        )

    item_map = {item["ticket_type_id"]: item["quantity"] for item in items}
    prepared: list[tuple[TicketType, int, Decimal]] = []
    total_amount = ZERO_MONEY

    for tt_id in requested_ids:
        tt = locked_types[tt_id]
        qty = item_map[tt_id]

        if qty < 1:
            raise ValidationDomainError(
                "Validation failed.",
                details={"quantity": ["Quantity must be at least 1."]},
            )
        if now < tt.sale_start or now > tt.sale_end:
            raise ValidationDomainError(
                f"Ticket type '{tt.name}' is outside its sale window.",
                code="SALE_WINDOW_CLOSED",
            )
        if qty > tt.max_per_purchase:
            raise ValidationDomainError(
                f"Cannot purchase more than {tt.max_per_purchase} of '{tt.name}' in one order.",
                code="EXCEEDS_MAX_PER_PURCHASE",
            )
        if tt.remaining <= 0:
            raise ConflictError(
                f"Ticket type '{tt.name}' is sold out.",
                code="SOLD_OUT",
            )
        if qty > tt.remaining:
            raise ConflictError(
                f"Only {tt.remaining} ticket(s) remaining for '{tt.name}'.",
                code="INSUFFICIENT_INVENTORY",
            )

        tt.sold_quantity += qty
        tt.save(update_fields=["sold_quantity", "updated_at"])

        unit_price = quantize_money(tt.price)
        line_total = quantize_money(unit_price * qty)
        total_amount = quantize_money(total_amount + line_total)
        prepared.append((tt, qty, unit_price))

    return prepared, total_amount


@transaction.atomic
def create_booking(
    *,
    user: User,
    event_id: int,
    items: list[dict[str, int]],
) -> Booking:
    """Create a PENDING online booking after reserving ticket inventory atomically."""
    event = Event.objects.select_for_update(of=("self",)).filter(pk=event_id).first()
    if event is None:
        raise NotFoundDomainError("Event not found.")

    prepared_items, total_amount = reserve_inventory_and_prepare_items(
        event=event,
        items=items,
    )

    booking = Booking.objects.create(
        reference=_generate_booking_reference(),
        attendee=user,
        event=event,
        channel=Booking.Channel.ONLINE,
        pos_user=None,
        status=Booking.Status.PENDING,
        total_amount=total_amount,
    )
    BookingItem.objects.bulk_create(
        [
            BookingItem(
                booking=booking,
                ticket_type=tt,
                quantity=qty,
                unit_price=unit_price,
            )
            for tt, qty, unit_price in prepared_items
        ]
    )
    return booking


@transaction.atomic
def initiate_payment(*, booking_id: int, user: User) -> tuple[Payment, bool]:
    """
    Initiate a simulated online payment for an attendee's PENDING booking.

    Returns (payment, created). Reuses an existing INITIATED payment idempotently.
    """
    booking = (
        Booking.objects.select_for_update()
        .filter(pk=booking_id, attendee=user)
        .first()
    )
    if booking is None:
        raise NotFoundDomainError("Booking not found.")
    if booking.status == Booking.Status.CONFIRMED:
        raise ConflictError(
            "This booking is already confirmed.",
            code="BOOKING_ALREADY_CONFIRMED",
        )
    if booking.status != Booking.Status.PENDING:
        raise ConflictError(
            "Payment can only be initiated for pending bookings.",
            code="INVALID_BOOKING_STATUS",
        )

    existing = (
        Payment.objects.select_for_update()
        .filter(booking=booking, status=Payment.Status.INITIATED)
        .first()
    )
    if existing is not None:
        return existing, False

    payment = Payment.objects.create(
        booking=booking,
        method=Payment.Method.SIMULATED_ONLINE,
        amount=booking.total_amount,
        status=Payment.Status.INITIATED,
    )
    return payment, True


def _release_booking_inventory(booking: Booking) -> None:
    """Release reserved inventory for a booking inside an active transaction."""
    items = list(
        BookingItem.objects.filter(booking=booking).order_by("ticket_type_id")
    )
    tt_ids = [item.ticket_type_id for item in items]
    locked_types = {
        tt.id: tt
        for tt in TicketType.objects.select_for_update()
        .filter(id__in=tt_ids)
        .order_by("id")
    }
    for item in items:
        tt = locked_types[item.ticket_type_id]
        tt.sold_quantity = max(0, tt.sold_quantity - item.quantity)
        tt.save(update_fields=["sold_quantity", "updated_at"])


@transaction.atomic
def simulate_payment(
    *,
    payment_id: int,
    user: User,
    result: str,
) -> tuple[Payment, bool]:
    """
    Complete or fail a simulated online payment atomically and idempotently.

    Returns (payment, already_processed).
    """
    if result not in {"success", "failure"}:
        raise ValidationDomainError(
            "Validation failed.",
            details={"result": ["Result must be 'success' or 'failure'."]},
        )

    payment = (
        Payment.objects.select_for_update()
        .filter(pk=payment_id, booking__attendee=user)
        .first()
    )
    if payment is None:
        raise NotFoundDomainError("Payment not found.")

    booking = (
        Booking.objects.select_for_update()
        .select_related("event", "event__organizer")
        .get(pk=payment.booking_id)
    )

    # Idempotency guard: already finalized payments are never processed twice
    if payment.status in (Payment.Status.SUCCESS, Payment.Status.FAILED):
        return payment, True

    now = timezone.now()
    if result == "success":
        event = Event.objects.select_for_update(of=("self",)).get(pk=booking.event_id)
        if event.status == Event.Status.CANCELLED:
            raise ConflictError(
                "Cannot complete payment for a cancelled event.",
                code="EVENT_CANCELLED",
            )
        payment.status = Payment.Status.SUCCESS
        payment.completed_at = now
        payment.save(update_fields=["status", "completed_at"])

        booking.status = Booking.Status.CONFIRMED
        booking.confirmed_at = now
        booking.save(update_fields=["status", "confirmed_at"])

        issue_tickets_for_booking(booking)
        record_sale_for_booking(booking)
    else:
        payment.status = Payment.Status.FAILED
        payment.completed_at = now
        payment.save(update_fields=["status", "completed_at"])

        booking.status = Booking.Status.FAILED
        booking.save(update_fields=["status"])

        _release_booking_inventory(booking)

    return payment, False


@transaction.atomic
def release_expired_pending_bookings(*, older_than_minutes: int = 30) -> int:
    """Cancel stale PENDING bookings older than the cutoff and restore inventory."""
    cutoff = timezone.now() - timedelta(minutes=older_than_minutes)
    stale_bookings = list(
        Booking.objects.select_for_update(skip_locked=True)
        .filter(status=Booking.Status.PENDING, created_at__lt=cutoff)
        .order_by("id")
    )
    released_count = 0
    now = timezone.now()
    for booking in stale_bookings:
        if booking.payments.filter(status=Payment.Status.SUCCESS).exists():
            continue
        booking.payments.filter(status=Payment.Status.INITIATED).update(
            status=Payment.Status.FAILED,
            completed_at=now,
        )
        _release_booking_inventory(booking)
        booking.status = Booking.Status.CANCELLED
        booking.save(update_fields=["status"])
        released_count += 1
    return released_count
