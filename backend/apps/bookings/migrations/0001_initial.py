# Generated for Phase 3 Booking, BookingItem, and Payment models

from decimal import Decimal
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("events", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Booking",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reference", models.CharField(max_length=24, unique=True)),
                (
                    "channel",
                    models.CharField(
                        choices=[("ONLINE", "Online"), ("POS", "Point of Sale")],
                        default="ONLINE",
                        max_length=10,
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("PENDING", "Pending"),
                            ("CONFIRMED", "Confirmed"),
                            ("FAILED", "Failed"),
                            ("CANCELLED", "Cancelled"),
                        ],
                        default="PENDING",
                        max_length=12,
                    ),
                ),
                ("total_amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("confirmed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "attendee",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="bookings",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "event",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="bookings",
                        to="events.event",
                    ),
                ),
                (
                    "pos_user",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="pos_bookings",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "bookings_booking",
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["attendee", "created_at"], name="idx_booking_attendee_created"),
                    models.Index(fields=["event", "channel"], name="idx_booking_event_channel"),
                    models.Index(fields=["status"], name="idx_booking_status"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(
                                ("attendee__isnull", False),
                                ("channel", "ONLINE"),
                                ("pos_user__isnull", True),
                            ),
                            models.Q(("channel", "POS"), ("pos_user__isnull", False)),
                            _connector="OR",
                        ),
                        name="bookings_booking_channel_actor_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("channel__in", ["ONLINE", "POS"])),
                        name="bookings_booking_valid_channel",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("status__in", ["PENDING", "CONFIRMED", "FAILED", "CANCELLED"])),
                        name="bookings_booking_valid_status",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("total_amount__gte", Decimal("0.00"))),
                        name="bookings_booking_total_non_negative",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="BookingItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("quantity", models.PositiveIntegerField()),
                ("unit_price", models.DecimalField(decimal_places=2, max_digits=12)),
                (
                    "booking",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="items",
                        to="bookings.booking",
                    ),
                ),
                (
                    "ticket_type",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="booking_items",
                        to="events.tickettype",
                    ),
                ),
            ],
            options={
                "db_table": "bookings_booking_item",
                "ordering": ["id"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("quantity__gte", 1)),
                        name="bookings_item_qty_positive",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("unit_price__gte", Decimal("0.00"))),
                        name="bookings_item_unit_price_non_negative",
                    ),
                    models.UniqueConstraint(
                        fields=("booking", "ticket_type"),
                        name="bookings_item_unique_booking_ticket_type",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="Payment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "method",
                    models.CharField(
                        choices=[("SIMULATED_ONLINE", "Simulated Online"), ("CASH", "Cash")],
                        max_length=20,
                    ),
                ),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                (
                    "status",
                    models.CharField(
                        choices=[("INITIATED", "Initiated"), ("SUCCESS", "Success"), ("FAILED", "Failed")],
                        default="INITIATED",
                        max_length=12,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "booking",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="payments",
                        to="bookings.booking",
                    ),
                ),
            ],
            options={
                "db_table": "bookings_payment",
                "ordering": ["-created_at"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("method__in", ["SIMULATED_ONLINE", "CASH"])),
                        name="bookings_payment_valid_method",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("status__in", ["INITIATED", "SUCCESS", "FAILED"])),
                        name="bookings_payment_valid_status",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("amount__gte", Decimal("0.00"))),
                        name="bookings_payment_amount_non_negative",
                    ),
                    models.UniqueConstraint(
                        condition=models.Q(("status", "SUCCESS")),
                        fields=("booking",),
                        name="bookings_payment_one_success_per_booking",
                    ),
                    models.UniqueConstraint(
                        condition=models.Q(("status", "INITIATED")),
                        fields=("booking",),
                        name="bookings_payment_one_initiated_per_booking",
                    ),
                ],
            },
        ),
    ]
