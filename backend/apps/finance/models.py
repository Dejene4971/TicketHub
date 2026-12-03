"""Financial configuration, payout accounts/requests, and append-only ledger models."""

from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import models
from django.db.models import Q


class PlatformSettings(models.Model):
    """Singleton platform configuration row for platform fee percentage."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    fee_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("5.00"),
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_platform_settings",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "finance_platform_settings"
        verbose_name = "Platform Settings"
        verbose_name_plural = "Platform Settings"
        constraints = [
            models.CheckConstraint(
                condition=Q(id=1),
                name="finance_platform_settings_singleton",
            ),
            models.CheckConstraint(
                condition=Q(
                    fee_percent__gte=Decimal("0.00"),
                    fee_percent__lte=Decimal("100.00"),
                ),
                name="finance_platform_fee_percent_range",
            ),
        ]

    @classmethod
    def get_solo(cls) -> "PlatformSettings":
        default_fee = getattr(
            settings, "DEFAULT_PLATFORM_FEE_PERCENT", Decimal("5.00")
        )
        obj, _ = cls.objects.get_or_create(
            id=1,
            defaults={"fee_percent": default_fee},
        )
        return obj

    def __str__(self) -> str:
        return f"PlatformSettings (fee={self.fee_percent}%)"


class PayoutAccount(models.Model):
    """Registered bank or mobile-money payout destination owned by an organizer."""

    class AccountType(models.TextChoices):
        BANK = "BANK", "Bank Account"
        MOBILE_MONEY = "MOBILE_MONEY", "Mobile Money"

    organizer = models.ForeignKey(
        "accounts.OrganizerProfile",
        on_delete=models.CASCADE,
        related_name="payout_accounts",
    )
    account_type = models.CharField(
        max_length=20,
        choices=AccountType.choices,
        default=AccountType.BANK,
    )
    bank_name = models.CharField(max_length=120)
    account_name = models.CharField(max_length=255)
    account_number = models.CharField(max_length=64)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "finance_payout_account"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(account_type__in=["BANK", "MOBILE_MONEY"]),
                name="finance_payout_account_valid_type",
            ),
        ]

    @property
    def masked_account_number(self) -> str:
        num = self.account_number or ""
        if len(num) <= 4:
            return "*" * len(num)
        return f"{'*' * (len(num) - 4)}{num[-4:]}"

    def __str__(self) -> str:
        return f"{self.bank_name} ({self.masked_account_number})"


class PayoutRequest(models.Model):
    """Organizer payout request reviewed and approved/rejected by an administrator."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    organizer = models.ForeignKey(
        "accounts.OrganizerProfile",
        on_delete=models.PROTECT,
        related_name="payout_requests",
    )
    payout_account = models.ForeignKey(
        PayoutAccount,
        on_delete=models.PROTECT,
        related_name="payout_requests",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    admin_notes = models.TextField(blank=True, default="")
    requested_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_payouts",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "finance_payout_request"
        ordering = ["-requested_at"]
        indexes = [
            models.Index(fields=["organizer", "status"], name="idx_payout_org_status"),
            models.Index(fields=["status", "requested_at"], name="idx_payout_status_req"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="finance_payout_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["PENDING", "APPROVED", "REJECTED"]),
                name="finance_payout_valid_status",
            ),
        ]

    def __str__(self) -> str:
        return f"Payout #{self.id} - {self.organizer.organization_name} ({self.amount} {self.status})"


class FinancialTransaction(models.Model):
    """
    Append-only financial ledger.

    Updates and deletes are blocked at the model layer (and in Django admin).
    Partial unique constraints enforce at most one SALE and one PLATFORM_FEE row
    per booking, and at most one PAYOUT row per payout_request.
    """

    class TransactionType(models.TextChoices):
        SALE = "SALE", "Ticket Sale"
        PLATFORM_FEE = "PLATFORM_FEE", "Platform Fee"
        PAYOUT = "PAYOUT", "Organizer Payout"

    class Channel(models.TextChoices):
        ONLINE = "ONLINE", "Online"
        POS = "POS", "Point of Sale"

    organizer = models.ForeignKey(
        "accounts.OrganizerProfile",
        on_delete=models.PROTECT,
        related_name="financial_transactions",
    )
    type = models.CharField(max_length=20, choices=TransactionType.choices)
    channel = models.CharField(
        max_length=10,
        choices=Channel.choices,
        null=True,
        blank=True,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_transactions",
    )
    payout_request = models.ForeignKey(
        PayoutRequest,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_transactions",
    )
    event = models.ForeignKey(
        "events.Event",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="financial_transactions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "finance_financial_transaction"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["organizer", "type"], name="idx_ftx_org_type"),
            models.Index(fields=["organizer", "created_at"], name="idx_ftx_org_created"),
            models.Index(fields=["event"], name="idx_ftx_event"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(type__in=["SALE", "PLATFORM_FEE", "PAYOUT"]),
                name="finance_tx_valid_type",
            ),
            models.CheckConstraint(
                condition=Q(channel__isnull=True) | Q(channel__in=["ONLINE", "POS"]),
                name="finance_tx_valid_channel",
            ),
            models.CheckConstraint(
                condition=Q(amount__gte=Decimal("0.00")),
                name="finance_tx_amount_non_negative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(type="PAYOUT", amount__gt=Decimal("0.00"))
                    | Q(type__in=["SALE", "PLATFORM_FEE"])
                ),
                name="finance_tx_payout_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        type__in=["SALE", "PLATFORM_FEE"],
                        booking__isnull=False,
                        payout_request__isnull=True,
                        channel__in=["ONLINE", "POS"],
                    )
                    | Q(
                        type="PAYOUT",
                        payout_request__isnull=False,
                        booking__isnull=True,
                        channel__isnull=True,
                    )
                ),
                name="finance_tx_type_refs_valid",
            ),
            models.UniqueConstraint(
                fields=["booking"],
                condition=Q(type="SALE"),
                name="finance_tx_one_sale_per_booking",
            ),
            models.UniqueConstraint(
                fields=["booking"],
                condition=Q(type="PLATFORM_FEE"),
                name="finance_tx_one_fee_per_booking",
            ),
            models.UniqueConstraint(
                fields=["payout_request"],
                condition=Q(type="PAYOUT"),
                name="finance_tx_one_payout_per_request",
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding or self.pk is not None:
            raise ValueError(
                "FinancialTransaction records are append-only and cannot be modified."
            )
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ValueError(
            "FinancialTransaction records are append-only and cannot be deleted."
        )

    def __str__(self) -> str:
        return f"{self.type} {self.amount} ({self.organizer.organization_name})"
