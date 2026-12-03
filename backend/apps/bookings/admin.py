from typing import Any

from django.contrib import admin
from django.http import HttpRequest

from apps.bookings.models import Booking, BookingItem, Payment


class BookingItemInline(admin.TabularInline):
    model = BookingItem
    extra = 0
    readonly_fields = ("ticket_type", "quantity", "unit_price")


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ("method", "amount", "status", "created_at", "completed_at")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("id", "reference", "event", "channel", "status", "total_amount", "created_at")
    list_filter = ("channel", "status")
    search_fields = ("reference", "attendee__email", "event__title")
    raw_id_fields = ("attendee", "pos_user", "event")
    readonly_fields = ("reference", "total_amount", "created_at", "confirmed_at")
    inlines = [BookingItemInline, PaymentInline]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "method", "amount", "status", "created_at", "completed_at")
    list_filter = ("method", "status")
    search_fields = ("booking__reference",)
    readonly_fields = ("booking", "method", "amount", "status", "created_at", "completed_at")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
