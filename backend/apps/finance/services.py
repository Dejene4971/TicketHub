"""Finance, ledger, balance, and payout services."""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.accounts.models import OrganizerProfile, User
from apps.bookings.models import Booking
from apps.common.exceptions import (
    ConflictError,
    NotFoundDomainError,
    ValidationDomainError,
)
from apps.common.money import (
    ZERO_MONEY,
    calculate_percentage_fee,
    quantize_money,
)
from apps.finance.models import (
    FinancialTransaction,
    PayoutAccount,
    PayoutRequest,
    PlatformSettings,
)


def record_sale_for_booking(booking: Booking) -> None:
    """
    Append SALE and PLATFORM_FEE ledger rows for a confirmed booking or POS sale.

    Must be called inside the same transaction.atomic() block as booking confirmation.
    """
    settings_obj = PlatformSettings.get_solo()
    gross = quantize_money(booking.total_amount)
    fee = calculate_percentage_fee(gross, settings_obj.fee_percent)
    organizer = booking.event.organizer

    FinancialTransaction.objects.create(
        organizer=organizer,
        type=FinancialTransaction.TransactionType.SALE,
        channel=booking.channel,
        amount=gross,
        booking=booking,
        event=booking.event,
    )
    FinancialTransaction.objects.create(
        organizer=organizer,
        type=FinancialTransaction.TransactionType.PLATFORM_FEE,
        channel=booking.channel,
        amount=fee,
        booking=booking,
        event=booking.event,
    )


def get_organizer_balance(organizer: OrganizerProfile) -> dict[str, Decimal]:
    """
    Compute organizer financial summary strictly from persisted database records.

    Formula:
        gross_revenue = sum(SALE)
        platform_fees = sum(PLATFORM_FEE)
        net_income = gross_revenue - platform_fees
        approved_payouts = sum(PAYOUT)
        pending_payouts = sum(PayoutRequest.amount where status=PENDING)
        available_balance = net_income - approved_payouts - pending_payouts
    """
    tx_agg = FinancialTransaction.objects.filter(organizer=organizer).aggregate(
        gross_revenue=Coalesce(
            Sum("amount", filter=Q(type=FinancialTransaction.TransactionType.SALE)),
            ZERO_MONEY,
        ),
        platform_fees=Coalesce(
            Sum("amount", filter=Q(type=FinancialTransaction.TransactionType.PLATFORM_FEE)),
            ZERO_MONEY,
        ),
        approved_payouts=Coalesce(
            Sum("amount", filter=Q(type=FinancialTransaction.TransactionType.PAYOUT)),
            ZERO_MONEY,
        ),
    )
    pending_agg = PayoutRequest.objects.filter(
        organizer=organizer,
        status=PayoutRequest.Status.PENDING,
    ).aggregate(
        pending_payouts=Coalesce(Sum("amount"), ZERO_MONEY),
    )

    gross_revenue = quantize_money(tx_agg["gross_revenue"])
    platform_fees = quantize_money(tx_agg["platform_fees"])
    net_income = quantize_money(gross_revenue - platform_fees)
    approved_payouts = quantize_money(tx_agg["approved_payouts"])
    pending_payouts = quantize_money(pending_agg["pending_payouts"])
    available_balance = quantize_money(net_income - approved_payouts - pending_payouts)

    return {
        "gross_revenue": gross_revenue,
        "platform_fees": platform_fees,
        "net_income": net_income,
        "approved_payouts": approved_payouts,
        "pending_payouts": pending_payouts,
        "available_balance": available_balance,
    }


@transaction.atomic
def create_payout_account(
    *,
    organizer: OrganizerProfile,
    account_type: str,
    bank_name: str,
    account_name: str,
    account_number: str,
    is_active: bool = True,
) -> PayoutAccount:
    """Create a payout account owned by the organizer."""
    return PayoutAccount.objects.create(
        organizer=organizer,
        account_type=account_type,
        bank_name=bank_name.strip(),
        account_name=account_name.strip(),
        account_number=account_number.strip(),
        is_active=is_active,
    )


@transaction.atomic
def update_payout_account(
    *,
    account_id: int,
    organizer: OrganizerProfile,
    **data: Any,
) -> PayoutAccount:
    """Update a payout account owned by the organizer."""
    account = (
        PayoutAccount.objects.select_for_update()
        .filter(pk=account_id, organizer=organizer)
        .first()
    )
    if account is None:
        raise NotFoundDomainError("Payout account not found.")

    for field in ("account_type", "bank_name", "account_name", "account_number", "is_active"):
        if field in data:
            val = data[field]
            if isinstance(val, str):
                val = val.strip()
            setattr(account, field, val)
    account.save()
    return account


@transaction.atomic
def delete_payout_account(*, account_id: int, organizer: OrganizerProfile) -> None:
    """Delete a payout account if it is not referenced by any payout request."""
    account = (
        PayoutAccount.objects.select_for_update()
        .filter(pk=account_id, organizer=organizer)
        .first()
    )
    if account is None:
        raise NotFoundDomainError("Payout account not found.")
    if PayoutRequest.objects.filter(payout_account=account).exists():
        raise ConflictError(
            "Cannot delete a payout account referenced by existing payout requests.",
            code="PAYOUT_ACCOUNT_IN_USE",
        )
    account.delete()


@transaction.atomic
def submit_payout_request(
    *,
    organizer: OrganizerProfile,
    payout_account_id: int,
    amount: Decimal,
) -> PayoutRequest:
    """
    Submit a payout request after locking the OrganizerProfile row to serialize
    concurrent balance checks.
    """
    locked_organizer = OrganizerProfile.objects.select_for_update().get(pk=organizer.pk)

    payout_account = PayoutAccount.objects.filter(
        pk=payout_account_id,
        organizer=locked_organizer,
    ).first()
    if payout_account is None:
        raise NotFoundDomainError("Payout account not found.")
    if not payout_account.is_active:
        raise ValidationDomainError(
            "Selected payout account is inactive.",
            code="INACTIVE_PAYOUT_ACCOUNT",
        )

    requested_amount = quantize_money(amount)
    if requested_amount <= ZERO_MONEY:
        raise ValidationDomainError(
            "Validation failed.",
            details={"amount": ["Payout amount must be greater than 0.00."]},
        )

    balance = get_organizer_balance(locked_organizer)
    if requested_amount > balance["available_balance"]:
        raise ValidationDomainError(
            "Requested payout amount exceeds available balance.",
            code="INSUFFICIENT_BALANCE",
            details={"available_balance": f"{balance['available_balance']:.2f}"},
        )

    return PayoutRequest.objects.create(
        organizer=locked_organizer,
        payout_account=payout_account,
        amount=requested_amount,
        status=PayoutRequest.Status.PENDING,
    )


@transaction.atomic
def approve_payout_request(
    *,
    payout_request_id: int,
    admin_user: User,
    admin_notes: str = "",
) -> PayoutRequest:
    """
    Approve a pending payout request and append exactly one PAYOUT ledger row.

    Locks OrganizerProfile before PayoutRequest to stay deadlock-free with
    submit_payout_request.
    """
    org_id = (
        PayoutRequest.objects.filter(pk=payout_request_id)
        .values_list("organizer_id", flat=True)
        .first()
    )
    if org_id is None:
        raise NotFoundDomainError("Payout request not found.")

    organizer = OrganizerProfile.objects.select_for_update().get(pk=org_id)
    payout_request = (
        PayoutRequest.objects.select_for_update()
        .select_related("organizer", "payout_account", "reviewed_by")
        .get(pk=payout_request_id)
    )

    if payout_request.status != PayoutRequest.Status.PENDING:
        raise ConflictError(
            "This payout request has already been processed.",
            code="ALREADY_PROCESSED",
        )

    balance = get_organizer_balance(organizer)
    remaining_net = quantize_money(balance["net_income"] - balance["approved_payouts"])
    if remaining_net < payout_request.amount:
        raise ConflictError(
            "Organizer net income is insufficient to cover this payout.",
            code="INSUFFICIENT_BALANCE",
        )

    payout_request.status = PayoutRequest.Status.APPROVED
    payout_request.reviewed_by = admin_user
    payout_request.reviewed_at = timezone.now()
    payout_request.admin_notes = admin_notes.strip()
    payout_request.save(
        update_fields=["status", "reviewed_by", "reviewed_at", "admin_notes"]
    )

    FinancialTransaction.objects.create(
        organizer=organizer,
        type=FinancialTransaction.TransactionType.PAYOUT,
        channel=None,
        amount=payout_request.amount,
        payout_request=payout_request,
    )
    return payout_request


@transaction.atomic
def reject_payout_request(
    *,
    payout_request_id: int,
    admin_user: User,
    admin_notes: str = "",
) -> PayoutRequest:
    """Reject a pending payout request without creating a ledger row."""
    org_id = (
        PayoutRequest.objects.filter(pk=payout_request_id)
        .values_list("organizer_id", flat=True)
        .first()
    )
    if org_id is None:
        raise NotFoundDomainError("Payout request not found.")

    OrganizerProfile.objects.select_for_update().get(pk=org_id)
    payout_request = (
        PayoutRequest.objects.select_for_update()
        .select_related("organizer", "payout_account", "reviewed_by")
        .get(pk=payout_request_id)
    )

    if payout_request.status != PayoutRequest.Status.PENDING:
        raise ConflictError(
            "This payout request has already been processed.",
            code="ALREADY_PROCESSED",
        )

    payout_request.status = PayoutRequest.Status.REJECTED
    payout_request.reviewed_by = admin_user
    payout_request.reviewed_at = timezone.now()
    payout_request.admin_notes = admin_notes.strip()
    payout_request.save(
        update_fields=["status", "reviewed_by", "reviewed_at", "admin_notes"]
    )
    return payout_request


@transaction.atomic
def update_platform_settings(*, fee_percent: Decimal, admin_user: User) -> PlatformSettings:
    """Update platform fee percentage for future sales only."""
    quantized = quantize_money(fee_percent)
    if quantized < Decimal("0.00") or quantized > Decimal("100.00"):
        raise ValidationDomainError(
            "Validation failed.",
            details={"fee_percent": ["Fee percent must be between 0.00 and 100.00."]},
        )
    PlatformSettings.get_solo()
    settings_obj = PlatformSettings.objects.select_for_update().get(pk=1)
    settings_obj.fee_percent = quantized
    settings_obj.updated_by = admin_user
    settings_obj.save(update_fields=["fee_percent", "updated_by", "updated_at"])
    return settings_obj
