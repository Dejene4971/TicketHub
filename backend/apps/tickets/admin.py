from django.contrib import admin

from apps.tickets.models import CheckIn, Ticket


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket_number", "event", "status", "issued_at")
    list_filter = ("status", "event")
    search_fields = ("ticket_number", "event__title")
    raw_id_fields = ("booking_item", "event")
    readonly_fields = ("qr_token", "ticket_number", "issued_at")


@admin.register(CheckIn)
class CheckInAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket", "event", "scanner", "checked_in_at")
    list_filter = ("event",)
    search_fields = ("ticket__ticket_number", "scanner__email")
    raw_id_fields = ("ticket", "scanner", "event")
    readonly_fields = ("checked_in_at",)
