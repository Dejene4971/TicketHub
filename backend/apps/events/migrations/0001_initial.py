# Generated for Phase 2 Event and TicketType models

from decimal import Decimal
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("accounts", "0002_organizerprofile"),
    ]

    operations = [
        migrations.CreateModel(
            name="Event",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=255)),
                ("description", models.TextField()),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("CONCERT", "Concert"),
                            ("CONFERENCE", "Conference"),
                            ("WORKSHOP", "Workshop"),
                            ("SPORTS", "Sports"),
                            ("OTHER", "Other"),
                        ],
                        default="OTHER",
                        max_length=20,
                    ),
                ),
                ("venue", models.CharField(max_length=255)),
                ("starts_at", models.DateTimeField()),
                ("ends_at", models.DateTimeField()),
                ("image", models.ImageField(blank=True, null=True, upload_to="events/")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("DRAFT", "Draft"),
                            ("PUBLISHED", "Published"),
                            ("CANCELLED", "Cancelled"),
                        ],
                        default="DRAFT",
                        max_length=20,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "organizer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="events",
                        to="accounts.organizerprofile",
                    ),
                ),
            ],
            options={
                "db_table": "events_event",
                "ordering": ["starts_at", "-created_at"],
                "indexes": [
                    models.Index(fields=["status", "starts_at"], name="idx_event_status_starts"),
                    models.Index(fields=["category"], name="idx_event_category"),
                    models.Index(fields=["organizer"], name="idx_event_organizer"),
                    models.Index(fields=["title"], name="idx_event_title"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("ends_at__gt", models.F("starts_at"))),
                        name="events_event_ends_after_starts",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("category__in", ["CONCERT", "CONFERENCE", "WORKSHOP", "SPORTS", "OTHER"])),
                        name="events_event_valid_category",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("status__in", ["DRAFT", "PUBLISHED", "CANCELLED"])),
                        name="events_event_valid_status",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="TicketType",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120)),
                ("price", models.DecimalField(decimal_places=2, max_digits=12)),
                ("total_quantity", models.PositiveIntegerField()),
                ("sold_quantity", models.PositiveIntegerField(default=0)),
                ("sale_start", models.DateTimeField()),
                ("sale_end", models.DateTimeField()),
                ("max_per_purchase", models.PositiveIntegerField(default=10)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "event",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ticket_types",
                        to="events.event",
                    ),
                ),
            ],
            options={
                "db_table": "events_ticket_type",
                "ordering": ["price", "id"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("price__gte", Decimal("0.00"))),
                        name="events_tt_price_non_negative",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("total_quantity__gt", 0)),
                        name="events_tt_total_qty_positive",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("sold_quantity__gte", 0)),
                        name="events_tt_sold_qty_non_negative",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("sold_quantity__lte", models.F("total_quantity"))),
                        name="events_tt_sold_lte_total",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("sale_end__gt", models.F("sale_start"))),
                        name="events_tt_sale_end_after_start",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("max_per_purchase__gte", 1),
                            ("max_per_purchase__lte", models.F("total_quantity")),
                        ),
                        name="events_tt_max_per_purchase_valid",
                    ),
                    models.UniqueConstraint(
                        fields=("event", "name"),
                        name="events_tt_unique_event_name",
                    ),
                ],
            },
        ),
    ]
