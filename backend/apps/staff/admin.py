from django.contrib import admin

from apps.staff.models import (
    POSAccount,
    POSAssignment,
    ScannerAccount,
    ScannerAssignment,
)


@admin.register(POSAccount)
class POSAccountAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "organizer", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("user__email", "user__full_name", "organizer__organization_name")
    raw_id_fields = ("user", "organizer")


@admin.register(ScannerAccount)
class ScannerAccountAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "organizer", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("user__email", "user__full_name", "organizer__organization_name")
    raw_id_fields = ("user", "organizer")


@admin.register(POSAssignment)
class POSAssignmentAdmin(admin.ModelAdmin):
    list_display = ("id", "pos_account", "event", "assigned_at")
    raw_id_fields = ("pos_account", "event")


@admin.register(ScannerAssignment)
class ScannerAssignmentAdmin(admin.ModelAdmin):
    list_display = ("id", "scanner_account", "event", "assigned_at")
    raw_id_fields = ("scanner_account", "event")
