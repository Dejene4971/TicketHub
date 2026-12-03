# Generated for Phase 5 finance models

from decimal import Decimal
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("accounts", "0002_organizerprofile"),
        ("bookings", "0001_initial"),
        ("events", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PlatformSettings",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, primary_key=True, serialize=False)),
                ("fee_percent", models.DecimalField(decimal_places=2, default=Decimal("5.00"), max_digits=5)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "updated_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="updated_platform_settings",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Platform Settings",
                "verbose_name_plural": "Platform Settings",
                "db_table": "finance_platform_settings",
                "constraints": [
                    models.CheckConstraint(condition=models.Q(("id", 1)), name="finance_platform_settings_singleton"),
                    models.CheckConstraint(
                        condition=models.Q(("fee_percent__gte", Decimal("0.00")), ("fee_percent__lte", Decimal("100.00"))),
                        name="finance_platform_fee_percent_range",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PayoutAccount",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "account_type",
                    models.CharField(
                        choices=[("BANK", "Bank Account"), ("MOBILE_MONEY", "Mobile Money")],
                        default="BANK",
                        max_length=20,
                    ),
                ),
                ("bank_name", models.CharField(max_length=120)),
                ("account_name", models.CharField(max_length=255)),
                ("account_number", models.CharField(max_length=64)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "organizer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="payout_accounts",
                        to="accounts.organizerprofile",
                    ),
                ),
            ],
            options={
                "db_table": "finance_payout_account",
                "ordering": ["-created_at"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("account_type__in", ["BANK", "MOBILE_MONEY"])),
                        name="finance_payout_account_valid_type",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PayoutRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                (
                    "status",
                    models.CharField(
                        choices=[("PENDING", "Pending"), ("APPROVED", "Approved"), ("REJECTED", "Rejected")],
                        default="PENDING",
                        max_length=12,
                    ),
                ),
                ("admin_notes", models.TextField(blank=True, default="")),
                ("requested_at", models.DateTimeField(auto_now_add=True)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "organizer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="payout_requests",
                        to="accounts.organizerprofile",
                    ),
                ),
                (
                    "payout_account",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="payout_requests",
                        to="finance.payoutaccount",
                    ),
                ),
                (
                    "reviewed_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="reviewed_payouts",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "finance_payout_request",
                "ordering": ["-requested_at"],
                "indexes": [
                    models.Index(fields=["organizer", "status"], name="idx_payout_org_status"),
                    models.Index(fields=["status", "requested_at"], name="idx_payout_status_req"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("amount__gt", Decimal("0.00"))),
                        name="finance_payout_amount_positive",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("status__in", ["PENDING", "APPROVED", "REJECTED"])),
                        name="finance_payout_valid_status",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="FinancialTransaction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "type",
                    models.CharField(
                        choices=[
                            ("SALE", "Ticket Sale"),
                            ("PLATFORM_FEE", "Platform Fee"),
                            ("PAYOUT", "Organizer Payout"),
                        ],
                        max_length=20,
                    ),
                ),
                (
                    "channel",
                    models.CharField(
                        blank=True,
                        choices=[("ONLINE", "Online"), ("POS", "Point of Sale")],
                        max_length=10,
                        null=True,
                    ),
                ),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "booking",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="financial_transactions",
                        to="bookings.booking",
                    ),
                ),
                (
                    "event",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="financial_transactions",
                        to="events.event",
                    ),
                ),
                (
                    "organizer",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="financial_transactions",
                        to="accounts.organizerprofile",
                    ),
                ),
                (
                    "payout_request",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="financial_transactions",
                        to="finance.payoutrequest",
                    ),
                ),
            ],
            options={
                "db_table": "finance_financial_transaction",
                "ordering": ["-created_at", "-id"],
                "indexes": [
                    models.Index(fields=["organizer", "type"], name="idx_ftx_org_type"),
                    models.Index(fields=["organizer", "created_at"], name="idx_ftx_org_created"),
                    models.Index(fields=["event"], name="idx_ftx_event"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("type__in", ["SALE", "PLATFORM_FEE", "PAYOUT"])),
                        name="finance_tx_valid_type",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("channel__isnull", True), ("channel__in", ["ONLINE", "POS"]), _connector="OR"),
                        name="finance_tx_valid_channel",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("amount__gte", Decimal("0.00"))),
                        name="finance_tx_amount_non_negative",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(("amount__gt", Decimal("0.00")), ("type", "PAYOUT")),
                            ("type__in", ["SALE", "PLATFORM_FEE"]),
                            _connector="OR",
                        ),
                        name="finance_tx_payout_amount_positive",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(
                                ("booking__isnull", False),
                                ("channel__in", ["ONLINE", "POS"]),
                                ("payout_request__isnull", True),
                                ("type__in", ["SALE", "PLATFORM_FEE"]),
                            ),
                            models.Q(
                                ("booking__isnull", True),
                                ("channel__isnull", True),
                                ("payout_request__isnull", False),
                                ("type", "PAYOUT"),
                            ),
                            _connector="OR",
                        ),
                        name="finance_tx_type_refs_valid",
                    ),
                    models.UniqueConstraint(
                        condition=models.Q(("type", "SALE")),
                        fields=("booking",),
                        name="finance_tx_one_sale_per_booking",
                    ),
                    models.UniqueConstraint(
                        condition=models.Q(("type", "PLATFORM_FEE")),
                        fields=("booking",),
                        name="finance_tx_one_fee_per_booking",
                    ),
                    models.UniqueConstraint(
                        condition=models.Q(("type", "PAYOUT")),
                        fields=("payout_request",),
                        name="finance_tx_one_payout_per_request",
                    ),
                ],
            },
        ),
    ]
