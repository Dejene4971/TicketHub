from django.contrib import admin

from apps.events.models import Event, TicketType


class TicketTypeInline(admin.TabularInline):
    model = TicketType
    extra = 0
    readonly_fields = ("sold_quantity", "created_at")


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "organizer", "category", "status", "starts_at", "ends_at")
    list_filter = ("status", "category")
    search_fields = ("title", "venue", "organizer__organization_name")
    raw_id_fields = ("organizer",)
    inlines = [TicketTypeInline]


@admin.register(TicketType)
class TicketTypeAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "event",
        "price",
        "total_quantity",
        "sold_quantity",
        "sale_start",
        "sale_end",
    )
    search_fields = ("name", "event__title")
    raw_id_fields = ("event",)
    readonly_fields = ("sold_quantity", "created_at", "updated_at")
