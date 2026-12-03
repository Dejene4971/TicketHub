from django.contrib import admin

from apps.tickets.models import Ticket


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket_number", "event", "status", "issued_at")
    list_filter = ("status", "event")
    search_fields = ("ticket_number", "event__title")
    raw_id_fields = ("booking_item", "event")
    readonly_fields = ("qr_token", "ticket_number", "issued_at")
