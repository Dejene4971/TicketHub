"""Phase 5 tests for ledger, balance, payouts, platform settings, dashboards, and concurrency."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connections
from django.db.models import Sum
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.bookings.models import Booking, Payment
from apps.events.models import Event, TicketType
from apps.finance.models import (
    FinancialTransaction,
    PayoutAccount,
    PayoutRequest,
    PlatformSettings,
)
from apps.staff.models import POSAccount, POSAssignment, ScannerAccount, ScannerAssignment


def _setup_event(
    organizer_user: User,
    *,
    price: Decimal = Decimal("100.00"),
    qty: int = 50,
) -> tuple[Event, TicketType]:
    now = timezone.now()
    event = Event.objects.create(
        organizer=organizer_user.organizer_profile,
        title="Finance Test Event",
        description="Event for financial testing",
        category=Event.Category.CONCERT,
        venue="Grand Hall",
        starts_at=now + timedelta(days=5),
        ends_at=now + timedelta(days=5, hours=4),
        status=Event.Status.PUBLISHED,
    )
    tt = TicketType.objects.create(
        event=event,
        name="General",
        price=price,
        total_quantity=qty,
        sale_start=now - timedelta(hours=1),
        sale_end=now + timedelta(days=4),
        max_per_purchase=20,
    )
    return event, tt


def _complete_online_sale(
    make_auth_client: Callable[[User], APIClient],
    attendee_user: User,
    event_id: int,
    tt_id: int,
    quantity: int,
    *,
    result: str = "success",
) -> dict:
    client = make_auth_client(attendee_user)
    booking_id = client.post(
        "/api/bookings/",
        {"event_id": event_id, "items": [{"ticket_type_id": tt_id, "quantity": quantity}]},
        format="json",
    ).json()["id"]
    payment_id = client.post(f"/api/bookings/{booking_id}/payments/").json()["id"]
    return client.post(
        f"/api/payments/{payment_id}/simulate/",
        {"result": result},
        format="json",
    ).json()


@pytest.mark.django_db
class TestLedgerFeesAndConsistency:
    def test_online_and_pos_sales_record_ledger_with_decimal_rounding(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
        pos_user: User,
    ) -> None:
        # 33.30 * 5% = 1.665 -> ROUND_HALF_UP = 1.67
        event, tt = _setup_event(approved_organizer, price=Decimal("33.30"))
        pos_account = POSAccount.objects.create(
            user=pos_user, organizer=approved_organizer.organizer_profile, is_active=True
        )
        POSAssignment.objects.create(pos_account=pos_account, event=event)

        # Online confirmed sale
        _complete_online_sale(make_auth_client, attendee_user, event.id, tt.id, 1)

        # Online failed sale -> must write NO ledger rows
        _complete_online_sale(
            make_auth_client, attendee_user, event.id, tt.id, 1, result="failure"
        )

        # Online pending booking -> must write NO ledger rows
        make_auth_client(attendee_user).post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]},
            format="json",
        )

        # POS sale
        pos_res = make_auth_client(pos_user).post(
            "/api/pos/sales/",
            {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 2}]},
            format="json",
        )
        assert pos_res.status_code == 201

        sales = FinancialTransaction.objects.filter(type=FinancialTransaction.TransactionType.SALE)
        fees = FinancialTransaction.objects.filter(
            type=FinancialTransaction.TransactionType.PLATFORM_FEE
        )
        assert sales.count() == 2
        assert fees.count() == 2

        online_fee = fees.get(channel=FinancialTransaction.Channel.ONLINE)
        assert online_fee.amount == Decimal("1.67")

        # 66.60 * 5% = 3.33
        pos_fee = fees.get(channel=FinancialTransaction.Channel.POS)
        assert pos_fee.amount == Decimal("3.33")

        # Consistency checks: ledger SALE sum == confirmed Payment sum
        total_ledger_sales = sales.aggregate(s=Sum("amount"))["s"]
        total_confirmed_payments = Payment.objects.filter(
            status=Payment.Status.SUCCESS
        ).aggregate(s=Sum("amount"))["s"]
        assert total_ledger_sales == total_confirmed_payments == Decimal("99.90")

        for booking in Booking.objects.filter(status=Booking.Status.CONFIRMED):
            sale_tx = FinancialTransaction.objects.get(
                booking=booking, type=FinancialTransaction.TransactionType.SALE
            )
            assert sale_tx.amount == booking.total_amount

        assert FinancialTransaction.objects.filter(
            booking__status__in=[Booking.Status.PENDING, Booking.Status.FAILED]
        ).count() == 0

    def test_ledger_is_append_only_and_fee_change_applies_to_future_only(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        event, tt = _setup_event(approved_organizer, price=Decimal("100.00"))
        _complete_online_sale(make_auth_client, attendee_user, event.id, tt.id, 1)

        first_fee = FinancialTransaction.objects.get(
            type=FinancialTransaction.TransactionType.PLATFORM_FEE
        )
        assert first_fee.amount == Decimal("5.00")

        # Append-only guard
        with pytest.raises(ValueError):
            first_fee.amount = Decimal("1.00")
            first_fee.save()
        with pytest.raises(ValueError):
            first_fee.delete()

        # Admin updates fee to 10.00%
        admin_client = make_auth_client(admin_user)
        upd = admin_client.patch(
            "/api/admin/platform-settings/",
            {"fee_percent": "10.00"},
            format="json",
        )
        assert upd.status_code == 200
        assert PlatformSettings.get_solo().fee_percent == Decimal("10.00")

        # Historical fee remains 5.00; new sale gets 10.00
        _complete_online_sale(make_auth_client, attendee_user, event.id, tt.id, 1)
        first_fee.refresh_from_db()
        assert first_fee.amount == Decimal("5.00")
        fee_amounts = sorted(
            FinancialTransaction.objects.filter(
                type=FinancialTransaction.TransactionType.PLATFORM_FEE
            ).values_list("amount", flat=True)
        )
        assert fee_amounts == [Decimal("5.00"), Decimal("10.00")]


@pytest.mark.django_db
class TestBalanceAndPayoutWorkflow:
    def test_balance_and_payout_approve_reject_and_validation(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        approved_organizer: User,
        second_approved_organizer: User,
        attendee_user: User,
        pos_user: User,
    ) -> None:
        event, tt = _setup_event(approved_organizer, price=Decimal("100.00"))
        _complete_online_sale(make_auth_client, attendee_user, event.id, tt.id, 2)
        # Gross = 200.00, 5% fee = 10.00, Net = 190.00

        org_client = make_auth_client(approved_organizer)
        other_org_client = make_auth_client(second_approved_organizer)
        admin_client = make_auth_client(admin_user)

        # Create payout account
        acc_res = org_client.post(
            "/api/organizer/payout-accounts/",
            {
                "account_type": PayoutAccount.AccountType.BANK,
                "bank_name": "Commercial Bank",
                "account_name": "Approved Events Co",
                "account_number": "100012345678",
            },
            format="json",
        )
        assert acc_res.status_code == 201
        assert acc_res.json()["masked_account_number"] == "********5678"
        account_id = acc_res.json()["id"]

        # Other organizer cannot use or view this payout account
        assert other_org_client.get(f"/api/organizer/payout-accounts/{account_id}/").status_code == 404
        assert (
            other_org_client.post(
                "/api/organizer/payouts/",
                {"payout_account_id": account_id, "amount": "10.00"},
                format="json",
            ).status_code
            == 404
        )

        # Cannot request more than available balance (190.00)
        over_res = org_client.post(
            "/api/organizer/payouts/",
            {"payout_account_id": account_id, "amount": "191.00"},
            format="json",
        )
        assert over_res.status_code == 400
        assert over_res.json()["error"]["code"] == "INSUFFICIENT_BALANCE"

        # Non-positive amount rejected
        zero_res = org_client.post(
            "/api/organizer/payouts/",
            {"payout_account_id": account_id, "amount": "0.00"},
            format="json",
        )
        assert zero_res.status_code == 400

        # Submit two payout requests: 100.00 and 50.00
        p1 = org_client.post(
            "/api/organizer/payouts/",
            {"payout_account_id": account_id, "amount": "100.00"},
            format="json",
        )
        assert p1.status_code == 201
        p1_id = p1.json()["id"]

        p2 = org_client.post(
            "/api/organizer/payouts/",
            {"payout_account_id": account_id, "amount": "50.00"},
            format="json",
        )
        assert p2.status_code == 201
        p2_id = p2.json()["id"]

        bal_pending = org_client.get("/api/organizer/balance/").json()
        assert bal_pending == {
            "gross_revenue": "200.00",
            "platform_fees": "10.00",
            "net_income": "190.00",
            "approved_payouts": "0.00",
            "pending_payouts": "150.00",
            "available_balance": "40.00",
        }

        # Non-admin cannot approve/reject
        assert (
            org_client.post(f"/api/admin/payouts/{p1_id}/approve/", {}, format="json").status_code
            == 403
        )
        assert (
            make_auth_client(pos_user).get("/api/organizer/balance/").status_code
            == 403
        )

        # Approve p1 (100.00)
        app_res = admin_client.post(
            f"/api/admin/payouts/{p1_id}/approve/",
            {"admin_notes": "Paid via bank transfer"},
            format="json",
        )
        assert app_res.status_code == 200
        assert app_res.json()["status"] == PayoutRequest.Status.APPROVED

        # Duplicate sequential approval fails with 409 and creates no extra PAYOUT row
        dup_app = admin_client.post(f"/api/admin/payouts/{p1_id}/approve/", {}, format="json")
        assert dup_app.status_code == 409
        assert (
            FinancialTransaction.objects.filter(
                payout_request_id=p1_id,
                type=FinancialTransaction.TransactionType.PAYOUT,
            ).count()
            == 1
        )

        # Reject p2 (50.00) -> frees pending amount, writes NO ledger row
        rej_res = admin_client.post(
            f"/api/admin/payouts/{p2_id}/reject/",
            {"admin_notes": "Re-verify bank details"},
            format="json",
        )
        assert rej_res.status_code == 200
        assert rej_res.json()["status"] == PayoutRequest.Status.REJECTED

        bal_after = org_client.get("/api/organizer/balance/").json()
        assert bal_after == {
            "gross_revenue": "200.00",
            "platform_fees": "10.00",
            "net_income": "190.00",
            "approved_payouts": "100.00",
            "pending_payouts": "0.00",
            "available_balance": "90.00",
        }

        # Other organizer sees zero transactions and zero payouts
        assert other_org_client.get("/api/organizer/transactions/").json()["count"] == 0
        assert other_org_client.get("/api/organizer/payouts/").json()["count"] == 0


@pytest.mark.django_db
class TestDashboards:
    def test_role_dashboards(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        approved_organizer: User,
        pending_organizer: User,
        attendee_user: User,
        pos_user: User,
        scanner_user: User,
    ) -> None:
        event, tt = _setup_event(approved_organizer, price=Decimal("100.00"))
        pos_account = POSAccount.objects.create(
            user=pos_user, organizer=approved_organizer.organizer_profile, is_active=True
        )
        POSAssignment.objects.create(pos_account=pos_account, event=event)
        scanner_account = ScannerAccount.objects.create(
            user=scanner_user, organizer=approved_organizer.organizer_profile, is_active=True
        )
        ScannerAssignment.objects.create(scanner_account=scanner_account, event=event)

        _complete_online_sale(make_auth_client, attendee_user, event.id, tt.id, 2)
        pos_sale = make_auth_client(pos_user).post(
            "/api/pos/sales/",
            {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]},
            format="json",
        ).json()
        make_auth_client(scanner_user).post(
            "/api/tickets/validate/",
            {"ticket_identifier": pos_sale["tickets"][0]["qr_token"]},
            format="json",
        )

        # Pending organizer blocked
        pending_dash = make_auth_client(pending_organizer).get("/api/dashboard/")
        assert pending_dash.status_code == 403
        assert pending_dash.json()["error"]["code"] == "ORGANIZER_NOT_APPROVED"

        # Approved organizer dashboard
        org_dash = make_auth_client(approved_organizer).get("/api/dashboard/").json()
        assert org_dash["role"] == User.Role.ORGANIZER
        assert org_dash["total_events"] == 1
        assert org_dash["total_tickets_sold"] == 3
        assert org_dash["online_sales"] == 1
        assert org_dash["pos_sales"] == 1
        assert org_dash["gross_revenue"] == "300.00"
        assert org_dash["platform_fees"] == "15.00"
        assert org_dash["net_payable_income"] == "285.00"
        assert org_dash["available_balance"] == "285.00"

        # Admin dashboard
        admin_dash = make_auth_client(admin_user).get("/api/dashboard/").json()
        assert admin_dash["role"] == User.Role.ADMIN
        assert admin_dash["total_tickets_sold"] == 3
        assert admin_dash["total_online_sales"] == 1
        assert admin_dash["total_pos_sales"] == 1
        assert admin_dash["total_ticket_revenue"] == "300.00"
        assert admin_dash["total_platform_fees"] == "15.00"

        # POS, Scanner, Attendee dashboards
        pos_dash = make_auth_client(pos_user).get("/api/dashboard/").json()
        assert pos_dash["total_sales_count"] == 1
        assert pos_dash["total_cash_collected"] == "100.00"

        scan_dash = make_auth_client(scanner_user).get("/api/dashboard/").json()
        assert scan_dash["total_check_ins"] == 1
        assert "gross_revenue" not in scan_dash

        att_dash = make_auth_client(attendee_user).get("/api/dashboard/").json()
        assert att_dash["confirmed_bookings"] == 1
        assert att_dash["total_tickets"] == 2


@pytest.mark.django_db(transaction=True)
class TestPayoutConcurrency:
    def test_concurrent_payout_submissions_cannot_exceed_balance(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        # 100.00 gross, 5.00 fee => 95.00 available
        event, tt = _setup_event(approved_organizer, price=Decimal("100.00"))
        _complete_online_sale(make_auth_client, attendee_user, event.id, tt.id, 1)

        account = PayoutAccount.objects.create(
            organizer=approved_organizer.organizer_profile,
            account_type=PayoutAccount.AccountType.BANK,
            bank_name="Bank A",
            account_name="Org A",
            account_number="999900001111",
        )

        def submit(_: int) -> int:
            try:
                c = make_auth_client(approved_organizer)
                res = c.post(
                    "/api/organizer/payouts/",
                    {"payout_account_id": account.id, "amount": "60.00"},
                    format="json",
                )
                return res.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=5) as pool:
            statuses = list(pool.map(submit, range(5)))

        assert statuses.count(201) == 1
        assert statuses.count(400) == 4
        assert PayoutRequest.objects.filter(organizer=approved_organizer.organizer_profile).count() == 1

    def test_concurrent_payout_approval_creates_only_one_ledger_row(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        event, tt = _setup_event(approved_organizer, price=Decimal("100.00"))
        _complete_online_sale(make_auth_client, attendee_user, event.id, tt.id, 1)

        account = PayoutAccount.objects.create(
            organizer=approved_organizer.organizer_profile,
            account_type=PayoutAccount.AccountType.BANK,
            bank_name="Bank A",
            account_name="Org A",
            account_number="999900001111",
        )
        payout_id = make_auth_client(approved_organizer).post(
            "/api/organizer/payouts/",
            {"payout_account_id": account.id, "amount": "90.00"},
            format="json",
        ).json()["id"]

        def approve(_: int) -> int:
            try:
                c = make_auth_client(admin_user)
                res = c.post(
                    f"/api/admin/payouts/{payout_id}/approve/",
                    {"admin_notes": "Approved"},
                    format="json",
                )
                return res.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=5) as pool:
            statuses = list(pool.map(approve, range(5)))

        assert statuses.count(200) == 1
        assert statuses.count(409) == 4
        assert (
            FinancialTransaction.objects.filter(
                payout_request_id=payout_id,
                type=FinancialTransaction.TransactionType.PAYOUT,
            ).count()
            == 1
        )
