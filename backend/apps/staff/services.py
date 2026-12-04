"""Business logic services for organizer staff accounts, assignments, POS sales, and event stats."""

import secrets
from typing import Any

from django.db import transaction
from django.db.models import Count, IntegerField, Q, QuerySet, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.accounts.models import OrganizerProfile, User
from apps.bookings.models import Booking, BookingItem, Payment
from apps.bookings.services import reserve_inventory_and_prepare_items
from apps.common.exceptions import (
    NotFoundDomainError,
    PermissionDeniedDomainError,
    ValidationDomainError,
)
from apps.events.models import Event, TicketType
from apps.finance.services import record_sale_for_booking
from apps.staff.models import (
    POSAccount,
    POSAssignment,
    ScannerAccount,
    ScannerAssignment,
)
from apps.tickets.models import CheckIn
from apps.tickets.services import issue_tickets_for_booking


def _generate_pos_reference() -> str:
    return f"BK-{secrets.token_hex(4).upper()}"


@transaction.atomic
def create_staff_account(
    *,
    organizer: OrganizerProfile,
    email: str,
    password: str,
    full_name: str,
    phone: str = "",
    role: str,
    account_model: type[POSAccount] | type[ScannerAccount],
) -> POSAccount | ScannerAccount:
    """Atomically create a User (POS or SCANNER) and its staff account row."""
    normalized_email = email.strip().lower()
    if User.objects.filter(email__iexact=normalized_email).exists():
        raise ValidationDomainError(
            "Validation failed.",
            details={"email": ["A user with this email already exists."]},
        )
    user = User.objects.create_user(
        email=normalized_email,
        password=password,
        full_name=full_name.strip(),
        phone=phone.strip(),
        role=role,
        is_active=True,
    )
    return account_model.objects.create(
        user=user,
        organizer=organizer,
        is_active=True,
    )


@transaction.atomic
def update_staff_account(
    *,
    account_id: int,
    organizer: OrganizerProfile,
    account_model: type[POSAccount] | type[ScannerAccount],
    full_name: str | None = None,
    phone: str | None = None,
    is_active: bool | None = None,
    password: str | None = None,
) -> POSAccount | ScannerAccount:
    """Update staff details, active status (synced with User), or reset password."""
    account = (
        account_model.objects.select_for_update()
        .select_related("user")
        .filter(pk=account_id, organizer=organizer)
        .first()
    )
    if account is None:
        raise NotFoundDomainError("Staff account not found.")

    user = account.user
    user_fields: list[str] = []
    if full_name is not None:
        user.full_name = full_name.strip()
        user_fields.append("full_name")
    if phone is not None:
        user.phone = phone.strip()
        user_fields.append("phone")
    if is_active is not None:
        account.is_active = is_active
        account.save(update_fields=["is_active", "updated_at"])
        user.is_active = is_active
        user_fields.append("is_active")
    if password is not None:
        user.set_password(password)
        user_fields.append("password")

    if user_fields:
        user.save(update_fields=user_fields)

    return account


@transaction.atomic
def set_staff_event_assignments(
    *,
    account_id: int,
    organizer: OrganizerProfile,
    account_model: type[POSAccount] | type[ScannerAccount],
    assignment_model: type[POSAssignment] | type[ScannerAssignment],
    account_fk_name: str,
    event_ids: list[int],
) -> POSAccount | ScannerAccount:
    """Replace assigned events for a staff account, enforcing same-organizer ownership."""
    account = (
        account_model.objects.select_for_update()
        .select_related("user")
        .filter(pk=account_id, organizer=organizer)
        .first()
    )
    if account is None:
        raise NotFoundDomainError("Staff account not found.")

    unique_ids = list(dict.fromkeys(event_ids))
    if unique_ids:
        owned_events = list(
            Event.objects.filter(id__in=unique_ids, organizer=organizer)
        )
        if len(owned_events) != len(unique_ids):
            raise ValidationDomainError(
                "One or more events do not exist or belong to another organizer.",
                details={"event_ids": ["All assigned events must belong to your organization."]},
            )
    else:
        owned_events = []

    assignment_model.objects.filter(**{account_fk_name: account}).delete()
    if owned_events:
        assignment_model.objects.bulk_create(
            [
                assignment_model(**{account_fk_name: account, "event": event})
                for event in owned_events
            ]
        )
    return account


def get_active_pos_account(user: User) -> POSAccount:
    """Return the active POSAccount for an approved, active organizer or raise 403."""
    pos_account = (
        POSAccount.objects.select_related("organizer", "organizer__user")
        .filter(user=user)
        .first()
    )
    if (
        pos_account is None
        or not pos_account.is_active
        or pos_account.organizer.status != OrganizerProfile.Status.APPROVED
        or not pos_account.organizer.user.is_active
    ):
        raise PermissionDeniedDomainError(
            "POS account is inactive or organizer is not approved.",
            code="POS_ACCOUNT_INACTIVE",
        )
    return pos_account


def get_pos_assigned_events_queryset(user: User) -> QuerySet[Event]:
    """Return published events assigned to this active POS account."""
    pos_account = get_active_pos_account(user)
    return (
        Event.objects.select_related("organizer")
        .prefetch_related("ticket_types")
        .filter(
            pos_assignments__pos_account=pos_account,
            status=Event.Status.PUBLISHED,
        )
        .distinct()
        .order_by("starts_at")
    )


@transaction.atomic
def create_pos_sale(
    *,
    user: User,
    event_id: int,
    items: list[dict[str, int]],
) -> Booking:
    """
    Record an immediate point-of-sale cash sale in one atomic transaction.

    Verifies POS active status and assignment, locks TicketType rows, reserves
    inventory, creates Booking(channel=POS), Payment(method=CASH, status=SUCCESS),
    issues electronic tickets, and calls the Phase 5 finance ledger hook.
    """
    pos_account = get_active_pos_account(user)

    if not POSAssignment.objects.filter(
        pos_account=pos_account, event_id=event_id
    ).exists():
        raise PermissionDeniedDomainError(
            "You are not assigned to sell tickets for this event.",
            code="POS_NOT_ASSIGNED",
        )

    event = (
        Event.objects.select_for_update(of=("self",))
        .select_related("organizer")
        .filter(pk=event_id)
        .first()
    )
    if event is None:
        raise NotFoundDomainError("Event not found.")

    prepared_items, total_amount = reserve_inventory_and_prepare_items(
        event=event,
        items=items,
    )

    now = timezone.now()
    booking = Booking.objects.create(
        reference=_generate_pos_reference(),
        attendee=None,
        event=event,
        channel=Booking.Channel.POS,
        pos_user=user,
        status=Booking.Status.CONFIRMED,
        total_amount=total_amount,
        confirmed_at=now,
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
    Payment.objects.create(
        booking=booking,
        method=Payment.Method.CASH,
        amount=total_amount,
        status=Payment.Status.SUCCESS,
        completed_at=now,
    )
    issue_tickets_for_booking(booking)
    record_sale_for_booking(booking)
    return booking


def get_scoped_pos_sales_queryset(user: Any) -> QuerySet[Booking]:
    """
    Scope POS sales queryset:
    - POS: only sales created by this POS user
    - ORGANIZER: POS sales for own events
    - ADMIN: all POS sales
    """
    base_qs = (
        Booking.objects.select_related("event", "event__organizer", "pos_user")
        .prefetch_related("items", "items__ticket_type", "items__tickets", "payments")
        .filter(channel=Booking.Channel.POS)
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
    if user.role == User.Role.POS:
        return base_qs.filter(pos_user=user)
    return base_qs.none()


def get_organizer_event_stats(*, event_id: int, organizer: OrganizerProfile) -> dict[str, Any]:
    """Compute sales by channel/ticket type and check-in attendance via SQL aggregates."""
    event = Event.objects.filter(pk=event_id, organizer=organizer).first()
    if event is None:
        raise NotFoundDomainError("Event not found.")

    ticket_types = list(
        TicketType.objects.filter(event=event)
        .annotate(
            online_sold=Coalesce(
                Sum(
                    "booking_items__quantity",
                    filter=Q(
                        booking_items__booking__status=Booking.Status.CONFIRMED,
                        booking_items__booking__channel=Booking.Channel.ONLINE,
                    ),
                ),
                0,
                output_field=IntegerField(),
            ),
            pos_sold=Coalesce(
                Sum(
                    "booking_items__quantity",
                    filter=Q(
                        booking_items__booking__status=Booking.Status.CONFIRMED,
                        booking_items__booking__channel=Booking.Channel.POS,
                    ),
                ),
                0,
                output_field=IntegerField(),
            ),
        )
        .order_by("id")
    )

    checkin_by_tt = {
        row["ticket__booking_item__ticket_type_id"]: row["checked_in"]
        for row in CheckIn.objects.filter(event=event)
        .values("ticket__booking_item__ticket_type_id")
        .annotate(checked_in=Count("id"))
    }

    by_ticket_type: list[dict[str, Any]] = []
    total_online_sold = 0
    total_pos_sold = 0
    total_capacity = 0
    total_remaining = 0
    total_checked_in = 0

    for tt in ticket_types:
        checked_in = checkin_by_tt.get(tt.id, 0)
        confirmed_sold = tt.online_sold + tt.pos_sold
        total_online_sold += tt.online_sold
        total_pos_sold += tt.pos_sold
        total_capacity += tt.total_quantity
        total_remaining += tt.remaining
        total_checked_in += checked_in

        by_ticket_type.append(
            {
                "ticket_type_id": tt.id,
                "name": tt.name,
                "total_quantity": tt.total_quantity,
                "remaining": tt.remaining,
                "online_sold": tt.online_sold,
                "pos_sold": tt.pos_sold,
                "total_sold": confirmed_sold,
                "checked_in_count": checked_in,
            }
        )

    return {
        "event_id": event.id,
        "event_title": event.title,
        "event_status": event.status,
        "total_capacity": total_capacity,
        "total_remaining": total_remaining,
        "total_sold": total_online_sold + total_pos_sold,
        "online_sold": total_online_sold,
        "pos_sold": total_pos_sold,
        "checked_in_count": total_checked_in,
        "by_ticket_type": by_ticket_type,
    }
