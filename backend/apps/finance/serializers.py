"""Serializers for platform settings, payout accounts/requests, balances, and ledger."""

from decimal import Decimal

from rest_framework import serializers

from apps.finance.models import (
    FinancialTransaction,
    PayoutAccount,
    PayoutRequest,
    PlatformSettings,
)


class BalanceSerializer(serializers.Serializer):
    """Organizer balance summary derived from ledger and pending payout requests."""

    gross_revenue = serializers.DecimalField(max_digits=12, decimal_places=2)
    platform_fees = serializers.DecimalField(max_digits=12, decimal_places=2)
    net_income = serializers.DecimalField(max_digits=12, decimal_places=2)
    approved_payouts = serializers.DecimalField(max_digits=12, decimal_places=2)
    pending_payouts = serializers.DecimalField(max_digits=12, decimal_places=2)
    available_balance = serializers.DecimalField(max_digits=12, decimal_places=2)


class PayoutAccountSerializer(serializers.ModelSerializer):
    """Read serializer masking sensitive account numbers."""

    masked_account_number = serializers.CharField(read_only=True)

    class Meta:
        model = PayoutAccount
        fields = (
            "id",
            "account_type",
            "bank_name",
            "account_name",
            "masked_account_number",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PayoutAccountWriteSerializer(serializers.ModelSerializer):
    """Input serializer for creating or updating an organizer payout account."""

    class Meta:
        model = PayoutAccount
        fields = (
            "account_type",
            "bank_name",
            "account_name",
            "account_number",
            "is_active",
        )


class PayoutRequestSerializer(serializers.ModelSerializer):
    """Read representation of a payout request."""

    organizer_name = serializers.CharField(
        source="organizer.organization_name", read_only=True
    )
    payout_account_summary = PayoutAccountSerializer(
        source="payout_account", read_only=True
    )
    reviewed_by_email = serializers.EmailField(
        source="reviewed_by.email", read_only=True, default=None
    )

    class Meta:
        model = PayoutRequest
        fields = (
            "id",
            "organizer",
            "organizer_name",
            "payout_account",
            "payout_account_summary",
            "amount",
            "status",
            "admin_notes",
            "requested_at",
            "reviewed_by_email",
            "reviewed_at",
        )
        read_only_fields = fields


class PayoutRequestCreateSerializer(serializers.Serializer):
    """Input payload for submitting an organizer payout request."""

    payout_account_id = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )


class AdminPayoutDecisionSerializer(serializers.Serializer):
    """Optional administrator notes when approving or rejecting a payout."""

    admin_notes = serializers.CharField(required=False, allow_blank=True, default="")


class FinancialTransactionSerializer(serializers.ModelSerializer):
    """Read-only representation of an append-only financial ledger row."""

    organizer_name = serializers.CharField(
        source="organizer.organization_name", read_only=True
    )
    booking_reference = serializers.CharField(
        source="booking.reference", read_only=True, default=None
    )
    event_title = serializers.CharField(
        source="event.title", read_only=True, default=None
    )

    class Meta:
        model = FinancialTransaction
        fields = (
            "id",
            "organizer",
            "organizer_name",
            "type",
            "channel",
            "amount",
            "booking",
            "booking_reference",
            "payout_request",
            "event",
            "event_title",
            "created_at",
        )
        read_only_fields = fields


class PlatformSettingsSerializer(serializers.ModelSerializer):
    """Platform settings read serializer."""

    updated_by_email = serializers.EmailField(
        source="updated_by.email", read_only=True, default=None
    )

    class Meta:
        model = PlatformSettings
        fields = ("fee_percent", "updated_by_email", "updated_at")
        read_only_fields = fields


class PlatformSettingsUpdateSerializer(serializers.Serializer):
    """Input serializer for updating the platform fee percentage."""

    fee_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("0.00"),
        max_value=Decimal("100.00"),
    )
