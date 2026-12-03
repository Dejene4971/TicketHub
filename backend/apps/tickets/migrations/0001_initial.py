# Generated for Phase 3 Ticket model

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("bookings", "0001_initial"),
        ("events", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Ticket",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ticket_number", models.CharField(max_length=32, unique=True)),
                ("qr_token", models.CharField(max_length=64, unique=True)),
                (
                    "status",
                    models.CharField(
                        choices=[("VALID", "Valid"), ("USED", "Used"), ("CANCELLED", "Cancelled")],
                        default="VALID",
                        max_length=12,
                    ),
                ),
                ("issued_at", models.DateTimeField(auto_now_add=True)),
                (
                    "booking_item",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="tickets",
                        to="bookings.bookingitem",
                    ),
                ),
                (
                    "event",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="tickets",
                        to="events.event",
                    ),
                ),
            ],
            options={
                "db_table": "tickets_ticket",
                "ordering": ["-issued_at", "id"],
                "indexes": [
                    models.Index(fields=["qr_token"], name="idx_ticket_qr_token"),
                    models.Index(fields=["ticket_number"], name="idx_ticket_number"),
                    models.Index(fields=["event", "status"], name="idx_ticket_event_status"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("status__in", ["VALID", "USED", "CANCELLED"])),
                        name="tickets_ticket_valid_status",
                    ),
                ],
            },
        ),
    ]
