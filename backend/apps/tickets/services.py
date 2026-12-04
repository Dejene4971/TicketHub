"""Ticket issuance, QR code PNG generation, and PDF rendering services."""

import io
import secrets
from typing import Any

import qrcode
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, QuerySet
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from apps.accounts.models import OrganizerProfile, User
from apps.bookings.models import Booking, BookingItem
from apps.common.exceptions import NotFoundDomainError, PermissionDeniedDomainError
from apps.events.models import Event
from apps.staff.models import ScannerAccount, ScannerAssignment
from apps.tickets.models import CheckIn, Ticket


def _generate_ticket_number() -> str:
    return f"TH-{secrets.token_hex(5).upper()}"


def _generate_qr_token() -> str:
    return secrets.token_urlsafe(32)


def issue_tickets_for_booking(booking: Booking) -> list[Ticket]:
    """
    Create one Ticket per quantity unit for a confirmed booking or POS sale.

    Must be called inside an active transaction.atomic() block.
    """
    items = BookingItem.objects.select_related("ticket_type").filter(booking=booking)
    tickets_to_create: list[Ticket] = []
    for item in items:
        for _ in range(item.quantity):
            tickets_to_create.append(
                Ticket(
                    booking_item=item,
                    event_id=booking.event_id,
                    ticket_number=_generate_ticket_number(),
                    qr_token=_generate_qr_token(),
                    status=Ticket.Status.VALID,
                )
            )
    return Ticket.objects.bulk_create(tickets_to_create)


def get_scoped_tickets_queryset(user: Any) -> QuerySet[Ticket]:
    """
    Scope Ticket queryset by role:
    - ADMIN: all tickets
    - ORGANIZER: tickets belonging to own events
    - ATTENDEE: tickets from own bookings
    - POS: tickets from own POS sales
    - SCANNER / other: empty queryset (scanners use /api/tickets/validate/ and attendance)
    """
    base_qs = Ticket.objects.select_related(
        "event",
        "event__organizer",
        "booking_item",
        "booking_item__ticket_type",
        "booking_item__booking",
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
        return base_qs.filter(booking_item__booking__attendee=user)
    if user.role == User.Role.POS:
        return base_qs.filter(booking_item__booking__pos_user=user)
    return base_qs.none()


def generate_qr_png_bytes(qr_token: str) -> bytes:
    """
    Generate a PNG QR code encoding ONLY the random unguessable qr_token.

    Never embeds customer PII or payment data.
    """
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(qr_token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def generate_ticket_pdf_bytes(ticket: Ticket) -> bytes:
    """Render a downloadable electronic ticket PDF containing event info and QR code."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    # Card outline
    margin = 20 * mm
    card_top = height - margin
    card_height = 135 * mm
    pdf.setLineWidth(1.2)
    pdf.roundRect(margin, card_top - card_height, width - 2 * margin, card_height, 6)

    # Header
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(margin + 12 * mm, card_top - 16 * mm, "TicketHub Electronic Ticket")

    pdf.setFont("Helvetica", 10)
    pdf.drawString(
        margin + 12 * mm,
        card_top - 23 * mm,
        f"Status: {ticket.status}   |   Ticket #: {ticket.ticket_number}",
    )

    # Details on left
    y = card_top - 38 * mm
    line_gap = 9 * mm
    details = [
        ("Event", ticket.event.title),
        ("Venue", ticket.event.venue),
        (
            "Starts",
            ticket.event.starts_at.strftime("%Y-%m-%d %H:%M UTC"),
        ),
        (
            "Ends",
            ticket.event.ends_at.strftime("%Y-%m-%d %H:%M UTC"),
        ),
        ("Ticket Type", ticket.booking_item.ticket_type.name),
        ("Booking Ref", ticket.booking_item.booking.reference),
    ]
    for label, value in details:
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(margin + 12 * mm, y, f"{label}:")
        pdf.setFont("Helvetica", 10)
        pdf.drawString(margin + 42 * mm, y, str(value)[:60])
        y -= line_gap

    # QR code on right (encodes qr_token only)
    qr_png = generate_qr_png_bytes(ticket.qr_token)
    qr_image = ImageReader(io.BytesIO(qr_png))
    qr_size = 48 * mm
    qr_x = width - margin - qr_size - 12 * mm
    qr_y = card_top - 92 * mm
    pdf.drawImage(qr_image, qr_x, qr_y, width=qr_size, height=qr_size)

    pdf.setFont("Helvetica", 8)
    pdf.drawCentredString(qr_x + qr_size / 2, qr_y - 5 * mm, "Scan at entrance")

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _serialize_ticket_scan_info(ticket: Ticket) -> dict[str, Any]:
    """Return non-financial ticket/event metadata for scanner responses."""
    return {
        "id": ticket.id,
        "ticket_number": ticket.ticket_number,
        "status": ticket.status,
        "ticket_type": ticket.booking_item.ticket_type.name,
        "event_id": ticket.event_id,
        "event_name": ticket.event.title,
        "event_venue": ticket.event.venue,
        "event_starts_at": ticket.event.starts_at,
        "event_ends_at": ticket.event.ends_at,
    }


def _serialize_checkin_info(check_in: CheckIn | None) -> dict[str, Any] | None:
    if check_in is None:
        return None
    return {
        "id": check_in.id,
        "checked_in_at": check_in.checked_in_at,
        "scanner_email": check_in.scanner.email,
        "scanner_name": check_in.scanner.full_name,
    }


def get_active_scanner_account(user: User) -> ScannerAccount:
    """Return the active ScannerAccount for an approved, active organizer or raise 403."""
    scanner_account = (
        ScannerAccount.objects.select_related("organizer", "organizer__user")
        .filter(user=user)
        .first()
    )
    if (
        scanner_account is None
        or not scanner_account.is_active
        or scanner_account.organizer.status != OrganizerProfile.Status.APPROVED
        or not scanner_account.organizer.user.is_active
    ):
        raise PermissionDeniedDomainError(
            "Scanner account is inactive or organizer is not approved.",
            code="SCANNER_ACCOUNT_INACTIVE",
        )
    return scanner_account


@transaction.atomic
def validate_and_checkin_ticket(
    *,
    scanner_user: User,
    ticket_identifier: str,
    event_id: int | None = None,
) -> tuple[int, str, str, dict[str, Any] | None, dict[str, Any] | None]:
    """
    Atomically validate a ticket by qr_token or ticket_number and record check-in.

    Concurrency safety:
    - Locks the Ticket row via select_for_update().
    - Enforces at most one CheckIn per ticket at the DB level via OneToOneField
      (handling IntegrityError defensively).
    Returns (http_status, result_code, message, ticket_payload, check_in_payload).
    """
    identifier = ticket_identifier.strip()
    scanner_account = (
        ScannerAccount.objects.select_related("organizer", "organizer__user")
        .filter(user=scanner_user)
        .first()
    )
    if (
        scanner_account is None
        or not scanner_account.is_active
        or scanner_account.organizer.status != OrganizerProfile.Status.APPROVED
        or not scanner_account.organizer.user.is_active
    ):
        return (
            403,
            "NOT_ASSIGNED",
            "Scanner account is inactive or organizer is not approved.",
            None,
            None,
        )

    if event_id is not None:
        if not ScannerAssignment.objects.filter(
            scanner_account=scanner_account, event_id=event_id
        ).exists():
            return (
                403,
                "NOT_ASSIGNED",
                "Scanner is not assigned to the selected event.",
                None,
                None,
            )

    ticket = (
        Ticket.objects.select_for_update()
        .select_related(
            "event",
            "booking_item",
            "booking_item__ticket_type",
            "booking_item__booking",
        )
        .filter(Q(qr_token=identifier) | Q(ticket_number=identifier))
        .first()
    )
    if ticket is None:
        return (404, "NOT_FOUND", "Ticket not found.", None, None)

    if not ScannerAssignment.objects.filter(
        scanner_account=scanner_account, event_id=ticket.event_id
    ).exists():
        return (
            403,
            "NOT_ASSIGNED",
            "Scanner is not assigned to this ticket's event.",
            None,
            None,
        )

    ticket_info = _serialize_ticket_scan_info(ticket)

    if event_id is not None and ticket.event_id != event_id:
        return (
            409,
            "WRONG_EVENT",
            "Ticket belongs to a different event.",
            ticket_info,
            None,
        )

    if ticket.event.status == Event.Status.CANCELLED:
        return (
            409,
            "EVENT_CANCELLED",
            "This event has been cancelled.",
            ticket_info,
            None,
        )

    if ticket.status == Ticket.Status.CANCELLED:
        return (
            409,
            "TICKET_CANCELLED",
            "This ticket has been cancelled.",
            ticket_info,
            None,
        )

    if ticket.booking_item.booking.status != Booking.Status.CONFIRMED:
        return (
            409,
            "TICKET_NOT_CONFIRMED",
            "This ticket's booking is not confirmed.",
            ticket_info,
            None,
        )

    if ticket.status == Ticket.Status.USED:
        existing = CheckIn.objects.select_related("scanner").filter(ticket=ticket).first()
        return (
            409,
            "ALREADY_USED",
            "Ticket has already been checked in.",
            ticket_info,
            _serialize_checkin_info(existing),
        )

    try:
        with transaction.atomic():
            check_in = CheckIn.objects.create(
                ticket=ticket,
                scanner=scanner_user,
                event=ticket.event,
            )
    except IntegrityError:
        existing = CheckIn.objects.select_related("scanner").filter(ticket=ticket).first()
        return (
            409,
            "ALREADY_USED",
            "Ticket has already been checked in.",
            ticket_info,
            _serialize_checkin_info(existing),
        )

    ticket.status = Ticket.Status.USED
    ticket.save(update_fields=["status"])
    ticket_info["status"] = Ticket.Status.USED
    return (
        200,
        "VALID",
        "Ticket is valid. Check-in recorded.",
        ticket_info,
        _serialize_checkin_info(check_in),
    )


def get_scanner_assigned_events_queryset(user: User) -> QuerySet[Event]:
    """Return events assigned to this active scanner account (without financial fields)."""
    scanner_account = get_active_scanner_account(user)
    return (
        Event.objects.filter(scanner_assignments__scanner_account=scanner_account)
        .annotate(
            total_tickets_sold=Count(
                "tickets",
                filter=Q(tickets__booking_item__booking__status=Booking.Status.CONFIRMED),
                distinct=True,
            ),
            checked_in_count=Count("check_ins", distinct=True),
        )
        .order_by("starts_at")
    )


def get_event_attendance_data(
    *,
    event_id: int,
    user: User,
) -> tuple[Event, dict[str, int], QuerySet[CheckIn]]:
    """
    Retrieve attendance summary and check-in records for an authorized scanner,
    owning organizer, or admin.
    """
    if user.role == User.Role.ADMIN:
        event = Event.objects.filter(pk=event_id).first()
    elif user.role == User.Role.ORGANIZER:
        event = Event.objects.filter(
            pk=event_id, organizer=user.organizer_profile
        ).first()
    elif user.role == User.Role.SCANNER:
        scanner_account = get_active_scanner_account(user)
        event = Event.objects.filter(
            pk=event_id,
            scanner_assignments__scanner_account=scanner_account,
        ).first()
    else:
        event = None

    if event is None:
        raise NotFoundDomainError("Event not found.")

    total_sold = Ticket.objects.filter(
        event=event,
        booking_item__booking__status=Booking.Status.CONFIRMED,
    ).count()
    checked_in_count = CheckIn.objects.filter(event=event).count()
    summary = {
        "total_tickets_sold": total_sold,
        "checked_in_count": checked_in_count,
        "remaining_to_check_in": max(0, total_sold - checked_in_count),
    }
    check_ins = (
        CheckIn.objects.select_related(
            "ticket",
            "ticket__booking_item__ticket_type",
            "scanner",
        )
        .filter(event=event)
        .order_by("-checked_in_at")
    )
    return event, summary, check_ins
