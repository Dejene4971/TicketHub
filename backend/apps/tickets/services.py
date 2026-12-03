"""Ticket issuance, QR code PNG generation, and PDF rendering services."""

import io
import secrets
from typing import Any

import qrcode
from django.db.models import QuerySet
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from apps.accounts.models import User
from apps.bookings.models import Booking, BookingItem
from apps.tickets.models import Ticket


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
