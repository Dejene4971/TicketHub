from typing import Any

from django.contrib import admin
from django.http import HttpRequest

from apps.finance.models import (
    FinancialTransaction,
    PayoutAccount,
    PayoutRequest,
    PlatformSettings,
)


@admin.register(PlatformSettings)
class PlatformSettingsAdmin(admin.ModelAdmin):
    list_display = ("id", "fee_percent", "updated_by", "updated_at")
    readonly_fields = ("updated_at",)


@admin.register(PayoutAccount)
class PayoutAccountAdmin(admin.ModelAdmin):
    list_display = ("id", "organizer", "account_type", "bank_name", "masked_account_number", "is_active")
    list_filter = ("account_type", "is_active")
    search_fields = ("organizer__organization_name", "bank_name", "account_name")
    raw_id_fields = ("organizer",)


@admin.register(PayoutRequest)
class PayoutRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "organizer", "amount", "status", "requested_at", "reviewed_by", "reviewed_at")
    list_filter = ("status",)
    search_fields = ("organizer__organization_name",)
    raw_id_fields = ("organizer", "payout_account", "reviewed_by")
    readonly_fields = ("requested_at",)


@admin.register(FinancialTransaction)
class FinancialTransactionAdmin(admin.ModelAdmin):
    """Read-only admin view for append-only financial ledger rows."""

    list_display = ("id", "organizer", "type", "channel", "amount", "booking", "payout_request", "created_at")
    list_filter = ("type", "channel")
    search_fields = ("organizer__organization_name", "booking__reference")
    readonly_fields = (
        "organizer",
        "type",
        "channel",
        "amount",
        "booking",
        "payout_request",
        "event",
        "created_at",
    )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
