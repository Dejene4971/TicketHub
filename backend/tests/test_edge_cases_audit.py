"""Phase 7 edge-case and gap-closure tests completing coverage across all 14 PDF areas."""

from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal

import pytest
import qrcode
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.bookings.models import Booking, Payment
from apps.events.models import Event, TicketType
from apps.finance.models import FinancialTransaction, PayoutAccount, PayoutRequest
from apps.staff.models import POSAccount, POSAssignment, ScannerAccount, ScannerAssignment
from apps.tickets.models import Ticket
from tests.conftest import TEST_PASSWORD


@pytest.mark.django_db
class TestAuthAndEventEdgeCases:
    def test_token_refresh_and_admin_organizer_filtering(
        self,
        api_client: APIClient,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        approved_organizer: User,
        pending_organizer: User,
        attendee_user: User,
    ) -> None:
        login_res = api_client.post(
            "/api/auth/login/",
            {"email": attendee_user.email, "password": TEST_PASSWORD},
            format="json",
        )
        assert login_res.status_code == 200
        refresh = login_res.json()["refresh"]

        refresh_res = api_client.post(
            "/api/auth/token/refresh/",
            {"refresh": refresh},
            format="json",
        )
        assert refresh_res.status_code == 200
        assert "access" in refresh_res.json()

        admin_client = make_auth_client(admin_user)
        pending_list = admin_client.get("/api/admin/organizers/?status=PENDING").json()
        assert pending_list["count"] == 1
        assert pending_list["results"][0]["email"] == pending_organizer.email

        search_res = admin_client.get("/api/admin/organizers/?search=Approved").json()
        assert search_res["count"] == 1
        assert search_res["results"][0]["email"] == approved_organizer.email

    def test_ended_event_cannot_be_edited_and_admin_can_view_draft(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        approved_organizer: User,
    ) -> None:
        now = timezone.now()
        ended_event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Past Event",
            description="Already finished",
            category=Event.Category.OTHER,
            venue="Old Hall",
            starts_at=now - timedelta(days=2),
            ends_at=now - timedelta(days=1),
            status=Event.Status.PUBLISHED,
        )
        draft_event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Hidden Draft",
            description="Only owner and admin",
            category=Event.Category.CONCERT,
            venue="Studio",
            starts_at=now + timedelta(days=3),
            ends_at=now + timedelta(days=3, hours=3),
            status=Event.Status.DRAFT,
        )

        org_client = make_auth_client(approved_organizer)
        ended_patch = org_client.patch(
            f"/api/events/{ended_event.id}/",
            {"title": "Cannot Edit"},
            format="json",
        )
        assert ended_patch.status_code == 409
        assert ended_patch.json()["error"]["code"] == "EVENT_ENDED"

        admin_client = make_auth_client(admin_user)
        assert admin_client.get(f"/api/events/{draft_event.id}/").status_code == 200


@pytest.mark.django_db
class TestBookingQRAndStaffEdgeCases:
    def test_duplicate_ticket_type_sold_out_and_failed_to_success_idempotency(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        now = timezone.now()
        event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Edge Case Event",
            description="Details",
            category=Event.Category.CONCERT,
            venue="Arena",
            starts_at=now + timedelta(days=5),
            ends_at=now + timedelta(days=5, hours=4),
            status=Event.Status.PUBLISHED,
        )
        tt = TicketType.objects.create(
            event=event,
            name="Limited",
            price=Decimal("100.00"),
            total_quantity=1,
            sold_quantity=1,
            sale_start=now - timedelta(hours=1),
            sale_end=now + timedelta(days=4),
            max_per_purchase=1,
        )
        tt_ok = TicketType.objects.create(
            event=event,
            name="Standard",
            price=Decimal("50.00"),
            total_quantity=5,
            sale_start=now - timedelta(hours=1),
            sale_end=now + timedelta(days=4),
            max_per_purchase=5,
        )

        client = make_auth_client(attendee_user)

        # Duplicate ticket_type_id in single request rejected
        dup_res = client.post(
            "/api/bookings/",
            {
                "event_id": event.id,
                "items": [
                    {"ticket_type_id": tt_ok.id, "quantity": 1},
                    {"ticket_type_id": tt_ok.id, "quantity": 1},
                ],
            },
            format="json",
        )
        assert dup_res.status_code == 400

        # Sold out ticket returns 409 SOLD_OUT
        sold_out = client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]},
            format="json",
        )
        assert sold_out.status_code == 409
        assert sold_out.json()["error"]["code"] == "SOLD_OUT"

        # Failure followed by success simulation remains FAILED and creates no tickets/ledger
        booking_id = client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": tt_ok.id, "quantity": 1}]},
            format="json",
        ).json()["id"]
        payment_id = client.post(f"/api/bookings/{booking_id}/payments/").json()["id"]

        fail_res = client.post(
            f"/api/payments/{payment_id}/simulate/",
            {"result": "failure"},
            format="json",
        )
        assert fail_res.status_code == 200
        assert fail_res.json()["payment"]["status"] == Payment.Status.FAILED

        replay_success = client.post(
            f"/api/payments/{payment_id}/simulate/",
            {"result": "success"},
            format="json",
        )
        assert replay_success.status_code == 200
        assert replay_success.json()["already_processed"] is True
        assert replay_success.json()["payment"]["status"] == Payment.Status.FAILED
        assert Ticket.objects.filter(booking_item__booking_id=booking_id).count() == 0
        assert FinancialTransaction.objects.filter(booking_id=booking_id).count() == 0

    def test_qr_png_encodes_only_qr_token(
        self,
        monkeypatch: pytest.MonkeyPatch,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        now = timezone.now()
        event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="QR Payload Test",
            description="Details",
            category=Event.Category.CONCERT,
            venue="Arena",
            starts_at=now + timedelta(days=5),
            ends_at=now + timedelta(days=5, hours=4),
            status=Event.Status.PUBLISHED,
        )
        tt = TicketType.objects.create(
            event=event,
            name="Regular",
            price=Decimal("75.00"),
            total_quantity=10,
            sale_start=now - timedelta(hours=1),
            sale_end=now + timedelta(days=4),
            max_per_purchase=5,
        )
        client = make_auth_client(attendee_user)
        booking_id = client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]},
            format="json",
        ).json()["id"]
        payment_id = client.post(f"/api/bookings/{booking_id}/payments/").json()["id"]
        sim_res = client.post(
            f"/api/payments/{payment_id}/simulate/",
            {"result": "success"},
            format="json",
        ).json()
        ticket = sim_res["booking"]["tickets"][0]

        encoded_payloads: list[str] = []
        orig_add_data = qrcode.QRCode.add_data

        def spy_add_data(self: qrcode.QRCode, data: str, optimize: int = 20) -> None:
            encoded_payloads.append(str(data))
            orig_add_data(self, data, optimize=optimize)

        monkeypatch.setattr(qrcode.QRCode, "add_data", spy_add_data)

        qr_res = client.get(f"/api/tickets/{ticket['id']}/qr/")
        assert qr_res.status_code == 200
        assert encoded_payloads == [ticket["qr_token"]]

    def test_inactive_pos_and_scanner_accounts_blocked(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        pos_user: User,
        scanner_user: User,
    ) -> None:
        now = timezone.now()
        event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Staff Inactive Event",
            description="Details",
            category=Event.Category.CONFERENCE,
            venue="Hall",
            starts_at=now + timedelta(days=4),
            ends_at=now + timedelta(days=4, hours=4),
            status=Event.Status.PUBLISHED,
        )
        tt = TicketType.objects.create(
            event=event,
            name="Pass",
            price=Decimal("50.00"),
            total_quantity=10,
            sale_start=now - timedelta(hours=1),
            sale_end=now + timedelta(days=3),
            max_per_purchase=5,
        )
        pos_acc = POSAccount.objects.create(
            user=pos_user, organizer=approved_organizer.organizer_profile, is_active=False
        )
        POSAssignment.objects.create(pos_account=pos_acc, event=event)
        scan_acc = ScannerAccount.objects.create(
            user=scanner_user, organizer=approved_organizer.organizer_profile, is_active=False
        )
        ScannerAssignment.objects.create(scanner_account=scan_acc, event=event)

        pos_client = make_auth_client(pos_user)
        assert pos_client.get("/api/pos/events/").status_code == 403
        assert (
            pos_client.post(
                "/api/pos/sales/",
                {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]},
                format="json",
            ).status_code
            == 403
        )

        scan_client = make_auth_client(scanner_user)
        assert scan_client.get("/api/scanner/events/").status_code == 403
        assert (
            scan_client.post(
                "/api/tickets/validate/",
                {"ticket_identifier": "ANY"},
                format="json",
            ).status_code
            == 403
        )


@pytest.mark.django_db
class TestPayoutEdgeCases:
    def test_inactive_payout_account_in_use_delete_and_cross_transitions(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        now = timezone.now()
        event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Payout Edge Event",
            description="Details",
            category=Event.Category.CONCERT,
            venue="Hall",
            starts_at=now + timedelta(days=4),
            ends_at=now + timedelta(days=4, hours=4),
            status=Event.Status.PUBLISHED,
        )
        tt = TicketType.objects.create(
            event=event,
            name="Standard",
            price=Decimal("200.00"),
            total_quantity=10,
            sale_start=now - timedelta(hours=1),
            sale_end=now + timedelta(days=3),
            max_per_purchase=5,
        )

        att_client = make_auth_client(attendee_user)
        b_id = att_client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]},
            format="json",
        ).json()["id"]
        p_id = att_client.post(f"/api/bookings/{b_id}/payments/").json()["id"]
        att_client.post(
            f"/api/payments/{p_id}/simulate/", {"result": "success"}, format="json"
        )

        org_client = make_auth_client(approved_organizer)
        admin_client = make_auth_client(admin_user)

        inactive_acc = PayoutAccount.objects.create(
            organizer=approved_organizer.organizer_profile,
            account_type=PayoutAccount.AccountType.BANK,
            bank_name="Bank X",
            account_name="Org",
            account_number="111122223333",
            is_active=False,
        )
        res_inactive = org_client.post(
            "/api/organizer/payouts/",
            {"payout_account_id": inactive_acc.id, "amount": "50.00"},
            format="json",
        )
        assert res_inactive.status_code == 400
        assert res_inactive.json()["error"]["code"] == "INACTIVE_PAYOUT_ACCOUNT"

        active_acc = PayoutAccount.objects.create(
            organizer=approved_organizer.organizer_profile,
            account_type=PayoutAccount.AccountType.BANK,
            bank_name="Bank Y",
            account_name="Org",
            account_number="444455556666",
            is_active=True,
        )
        payout_id = org_client.post(
            "/api/organizer/payouts/",
            {"payout_account_id": active_acc.id, "amount": "100.00"},
            format="json",
        ).json()["id"]

        # Cannot delete payout account referenced by a payout request
        del_res = org_client.delete(f"/api/organizer/payout-accounts/{active_acc.id}/")
        assert del_res.status_code == 409

        # Reject then attempt approve -> 409 ALREADY_PROCESSED
        assert (
            admin_client.post(
                f"/api/admin/payouts/{payout_id}/reject/",
                {"admin_notes": "Rejected"},
                format="json",
            ).status_code
            == 200
        )
        assert (
            admin_client.post(
                f"/api/admin/payouts/{payout_id}/approve/",
                {},
                format="json",
            ).status_code
            == 409
        )
        assert PayoutRequest.objects.get(pk=payout_id).status == PayoutRequest.Status.REJECTED

        # Admin organizer balance endpoint
        bal_res = admin_client.get(
            f"/api/admin/organizers/{approved_organizer.organizer_profile.id}/balance/"
        )
        assert bal_res.status_code == 200
        assert bal_res.json()["available_balance"] == "190.00"
