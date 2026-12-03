"""Role-specific dashboard aggregation services (SQL aggregates, no row loops)."""

from typing import Any

from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.accounts.models import OrganizerProfile, User
from apps.bookings.models import Booking, BookingItem
from apps.common.money import ZERO_MONEY, quantize_money
from apps.events.models import Event
from apps.finance.models import FinancialTransaction, PayoutRequest
from apps.finance.services import get_organizer_balance
from apps.staff.models import POSAssignment, ScannerAssignment
from apps.tickets.models import CheckIn, Ticket


def get_organizer_dashboard(organizer: OrganizerProfile) -> dict[str, Any]:
    """Aggregate organizer events, channel sales, revenue, fees, payouts, and balance."""
    total_events = Event.objects.filter(organizer=organizer).count()

    ticket_agg = BookingItem.objects.filter(
        booking__event__organizer=organizer,
        booking__status=Booking.Status.CONFIRMED,
    ).aggregate(
        total_tickets_sold=Coalesce(Sum("quantity"), 0),
        online_tickets_sold=Coalesce(
            Sum("quantity", filter=Q(booking__channel=Booking.Channel.ONLINE)), 0
        ),
        pos_tickets_sold=Coalesce(
            Sum("quantity", filter=Q(booking__channel=Booking.Channel.POS)), 0
        ),
    )

    booking_agg = Booking.objects.filter(
        event__organizer=organizer,
        status=Booking.Status.CONFIRMED,
    ).aggregate(
        online_sales=Count("id", filter=Q(channel=Booking.Channel.ONLINE)),
        pos_sales=Count("id", filter=Q(channel=Booking.Channel.POS)),
    )

    channel_rev = FinancialTransaction.objects.filter(
        organizer=organizer,
        type=FinancialTransaction.TransactionType.SALE,
    ).aggregate(
        online_revenue=Coalesce(
            Sum("amount", filter=Q(channel=FinancialTransaction.Channel.ONLINE)),
            ZERO_MONEY,
        ),
        pos_revenue=Coalesce(
            Sum("amount", filter=Q(channel=FinancialTransaction.Channel.POS)),
            ZERO_MONEY,
        ),
    )

    payout_counts = PayoutRequest.objects.filter(organizer=organizer).aggregate(
        pending_payout_requests=Count("id", filter=Q(status=PayoutRequest.Status.PENDING)),
        approved_payout_count=Count("id", filter=Q(status=PayoutRequest.Status.APPROVED)),
    )

    balance = get_organizer_balance(organizer)

    return {
        "role": User.Role.ORGANIZER,
        "total_events": total_events,
        "total_tickets_sold": ticket_agg["total_tickets_sold"],
        "online_sales": booking_agg["online_sales"],
        "pos_sales": booking_agg["pos_sales"],
        "online_tickets_sold": ticket_agg["online_tickets_sold"],
        "pos_tickets_sold": ticket_agg["pos_tickets_sold"],
        "online_revenue": f"{quantize_money(channel_rev['online_revenue']):.2f}",
        "pos_revenue": f"{quantize_money(channel_rev['pos_revenue']):.2f}",
        "gross_revenue": f"{balance['gross_revenue']:.2f}",
        "platform_fees": f"{balance['platform_fees']:.2f}",
        "net_payable_income": f"{balance['net_income']:.2f}",
        "pending_payout_requests": payout_counts["pending_payout_requests"],
        "pending_payout_amount": f"{balance['pending_payouts']:.2f}",
        "approved_payouts": f"{balance['approved_payouts']:.2f}",
        "approved_payout_count": payout_counts["approved_payout_count"],
        "available_balance": f"{balance['available_balance']:.2f}",
    }


def get_admin_dashboard() -> dict[str, Any]:
    """Aggregate platform-wide organizers, events, sales, revenue, fees, and payouts."""
    org_agg = OrganizerProfile.objects.aggregate(
        total_organizers=Count("id"),
        approved_organizers=Count("id", filter=Q(status=OrganizerProfile.Status.APPROVED)),
        pending_organizers=Count("id", filter=Q(status=OrganizerProfile.Status.PENDING)),
    )
    total_events = Event.objects.count()

    ticket_agg = BookingItem.objects.filter(
        booking__status=Booking.Status.CONFIRMED,
    ).aggregate(
        total_tickets_sold=Coalesce(Sum("quantity"), 0),
    )

    booking_agg = Booking.objects.filter(
        status=Booking.Status.CONFIRMED,
    ).aggregate(
        total_online_sales=Count("id", filter=Q(channel=Booking.Channel.ONLINE)),
        total_pos_sales=Count("id", filter=Q(channel=Booking.Channel.POS)),
    )

    ledger_agg = FinancialTransaction.objects.aggregate(
        total_ticket_revenue=Coalesce(
            Sum("amount", filter=Q(type=FinancialTransaction.TransactionType.SALE)),
            ZERO_MONEY,
        ),
        total_platform_fees=Coalesce(
            Sum("amount", filter=Q(type=FinancialTransaction.TransactionType.PLATFORM_FEE)),
            ZERO_MONEY,
        ),
        online_revenue=Coalesce(
            Sum(
                "amount",
                filter=Q(
                    type=FinancialTransaction.TransactionType.SALE,
                    channel=FinancialTransaction.Channel.ONLINE,
                ),
            ),
            ZERO_MONEY,
        ),
        pos_revenue=Coalesce(
            Sum(
                "amount",
                filter=Q(
                    type=FinancialTransaction.TransactionType.SALE,
                    channel=FinancialTransaction.Channel.POS,
                ),
            ),
            ZERO_MONEY,
        ),
    )

    payout_agg = PayoutRequest.objects.aggregate(
        pending_payout_requests=Count("id", filter=Q(status=PayoutRequest.Status.PENDING)),
        pending_payout_amount=Coalesce(
            Sum("amount", filter=Q(status=PayoutRequest.Status.PENDING)),
            ZERO_MONEY,
        ),
        approved_payouts=Count("id", filter=Q(status=PayoutRequest.Status.APPROVED)),
        approved_payout_amount=Coalesce(
            Sum("amount", filter=Q(status=PayoutRequest.Status.APPROVED)),
            ZERO_MONEY,
        ),
        rejected_payouts=Count("id", filter=Q(status=PayoutRequest.Status.REJECTED)),
        rejected_payout_amount=Coalesce(
            Sum("amount", filter=Q(status=PayoutRequest.Status.REJECTED)),
            ZERO_MONEY,
        ),
    )

    return {
        "role": User.Role.ADMIN,
        "total_organizers": org_agg["total_organizers"],
        "approved_organizers": org_agg["approved_organizers"],
        "pending_organizers": org_agg["pending_organizers"],
        "total_events": total_events,
        "total_tickets_sold": ticket_agg["total_tickets_sold"],
        "total_online_sales": booking_agg["total_online_sales"],
        "total_pos_sales": booking_agg["total_pos_sales"],
        "online_revenue": f"{quantize_money(ledger_agg['online_revenue']):.2f}",
        "pos_revenue": f"{quantize_money(ledger_agg['pos_revenue']):.2f}",
        "total_ticket_revenue": f"{quantize_money(ledger_agg['total_ticket_revenue']):.2f}",
        "total_platform_fees": f"{quantize_money(ledger_agg['total_platform_fees']):.2f}",
        "pending_payout_requests": payout_agg["pending_payout_requests"],
        "pending_payout_amount": f"{quantize_money(payout_agg['pending_payout_amount']):.2f}",
        "approved_payouts": payout_agg["approved_payouts"],
        "approved_payout_amount": f"{quantize_money(payout_agg['approved_payout_amount']):.2f}",
        "rejected_payouts": payout_agg["rejected_payouts"],
        "rejected_payout_amount": f"{quantize_money(payout_agg['rejected_payout_amount']):.2f}",
    }


def get_pos_dashboard(user: User) -> dict[str, Any]:
    """Aggregate own POS sales totals."""
    pos_account = getattr(user, "pos_account", None)
    assigned_events_count = (
        POSAssignment.objects.filter(pos_account=pos_account).count()
        if pos_account is not None
        else 0
    )
    sales_agg = Booking.objects.filter(
        channel=Booking.Channel.POS,
        pos_user=user,
        status=Booking.Status.CONFIRMED,
    ).aggregate(
        total_sales_count=Count("id"),
        total_cash_collected=Coalesce(Sum("total_amount"), ZERO_MONEY),
    )
    tickets_agg = BookingItem.objects.filter(
        booking__channel=Booking.Channel.POS,
        booking__pos_user=user,
        booking__status=Booking.Status.CONFIRMED,
    ).aggregate(
        total_tickets_sold=Coalesce(Sum("quantity"), 0),
    )
    return {
        "role": User.Role.POS,
        "assigned_events_count": assigned_events_count,
        "total_sales_count": sales_agg["total_sales_count"],
        "total_tickets_sold": tickets_agg["total_tickets_sold"],
        "total_cash_collected": f"{quantize_money(sales_agg['total_cash_collected']):.2f}",
    }


def get_scanner_dashboard(user: User) -> dict[str, Any]:
    """Aggregate attendance totals for assigned events without financial fields."""
    scanner_account = getattr(user, "scanner_account", None)
    assigned_event_ids = (
        list(
            ScannerAssignment.objects.filter(scanner_account=scanner_account).values_list(
                "event_id", flat=True
            )
        )
        if scanner_account is not None
        else []
    )
    own_check_ins = CheckIn.objects.filter(scanner=user).count()
    assigned_events_check_ins = (
        CheckIn.objects.filter(event_id__in=assigned_event_ids).count()
        if assigned_event_ids
        else 0
    )
    return {
        "role": User.Role.SCANNER,
        "assigned_events_count": len(assigned_event_ids),
        "total_check_ins": own_check_ins,
        "assigned_events_total_check_ins": assigned_events_check_ins,
    }


def get_attendee_dashboard(user: User) -> dict[str, Any]:
    """Aggregate attendee booking and ticket counts."""
    booking_agg = Booking.objects.filter(attendee=user).aggregate(
        total_bookings=Count("id"),
        confirmed_bookings=Count("id", filter=Q(status=Booking.Status.CONFIRMED)),
    )
    total_tickets = Ticket.objects.filter(
        booking_item__booking__attendee=user,
    ).count()
    upcoming_events_count = (
        Ticket.objects.filter(
            booking_item__booking__attendee=user,
            status=Ticket.Status.VALID,
            event__status=Event.Status.PUBLISHED,
            event__ends_at__gt=timezone.now(),
        )
        .values("event_id")
        .distinct()
        .count()
    )
    return {
        "role": User.Role.ATTENDEE,
        "total_bookings": booking_agg["total_bookings"],
        "confirmed_bookings": booking_agg["confirmed_bookings"],
        "total_tickets": total_tickets,
        "upcoming_events_count": upcoming_events_count,
    }
