"""Phase 4 tests for staff accounts, POS sales, ticket validation, and concurrency."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.bookings.models import Booking, Payment
from apps.events.models import Event, TicketType
from apps.staff.models import POSAccount, POSAssignment, ScannerAccount, ScannerAssignment
from apps.tickets.models import CheckIn, Ticket
from tests.conftest import TEST_PASSWORD


def _make_event_and_ticket_type(
    organizer_user: User,
    *,
    title: str = "Expo Live",
    total_quantity: int = 20,
    price: Decimal = Decimal("150.00"),
    max_per_purchase: int | None = None,
) -> tuple[Event, TicketType]:
    now = timezone.now()
    event = Event.objects.create(
        organizer=organizer_user.organizer_profile,
        title=title,
        description="Event details",
        category=Event.Category.CONFERENCE,
        venue="Main Arena",
        starts_at=now + timedelta(days=5),
        ends_at=now + timedelta(days=5, hours=6),
        status=Event.Status.PUBLISHED,
    )
    tt = TicketType.objects.create(
        event=event,
        name="Standard",
        price=price,
        total_quantity=total_quantity,
        sale_start=now - timedelta(hours=2),
        sale_end=now + timedelta(days=4),
        max_per_purchase=max_per_purchase if max_per_purchase is not None else min(10, total_quantity),
    )
    return event, tt


@pytest.mark.django_db
class TestOrganizerStaffManagement:
    def test_organizer_creates_updates_and_assigns_staff_and_isolated_from_others(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        second_approved_organizer: User,
    ) -> None:
        org1_client = make_auth_client(approved_organizer)
        org2_client = make_auth_client(second_approved_organizer)

        event1, _ = _make_event_and_ticket_type(approved_organizer, title="Org1 Event")
        event2, _ = _make_event_and_ticket_type(second_approved_organizer, title="Org2 Event")

        # Create POS & Scanner accounts
        pos_res = org1_client.post(
            "/api/organizer/pos-accounts/",
            {
                "email": "pos.gate1@tickethub.test",
                "password": TEST_PASSWORD,
                "full_name": "POS Gate 1",
            },
            format="json",
        )
        assert pos_res.status_code == 201
        pos_id = pos_res.json()["id"]
        assert pos_res.json()["role"] == User.Role.POS

        scan_res = org1_client.post(
            "/api/organizer/scanner-accounts/",
            {
                "email": "scan.gate1@tickethub.test",
                "password": TEST_PASSWORD,
                "full_name": "Scanner Gate 1",
            },
            format="json",
        )
        assert scan_res.status_code == 201
        scan_id = scan_res.json()["id"]
        assert scan_res.json()["role"] == User.Role.SCANNER

        # Assign to own event succeeds
        assign_pos = org1_client.put(
            f"/api/organizer/pos-accounts/{pos_id}/events/",
            {"event_ids": [event1.id]},
            format="json",
        )
        assert assign_pos.status_code == 200
        assert [e["id"] for e in assign_pos.json()["assigned_events"]] == [event1.id]

        # Cannot assign to another organizer's event
        bad_assign = org1_client.put(
            f"/api/organizer/scanner-accounts/{scan_id}/events/",
            {"event_ids": [event2.id]},
            format="json",
        )
        assert bad_assign.status_code == 400

        # Other organizer cannot view or mutate org1's staff accounts
        assert org2_client.get(f"/api/organizer/pos-accounts/{pos_id}/").status_code == 404
        assert org2_client.get(f"/api/organizer/scanner-accounts/{scan_id}/").status_code == 404
        assert (
            org2_client.patch(
                f"/api/organizer/pos-accounts/{pos_id}/",
                {"is_active": False},
                format="json",
            ).status_code
            == 404
        )

        # Deactivating staff syncs user.is_active
        deact_res = org1_client.patch(
            f"/api/organizer/pos-accounts/{pos_id}/",
            {"is_active": False},
            format="json",
        )
        assert deact_res.status_code == 200
        assert deact_res.json()["is_active"] is False
        assert User.objects.get(email="pos.gate1@tickethub.test").is_active is False


@pytest.mark.django_db
class TestPOSSalesAndScoping:
    def test_pos_sale_flow_assignment_enforcement_and_isolation(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        pos_user: User,
    ) -> None:
        assigned_event, assigned_tt = _make_event_and_ticket_type(
            approved_organizer, title="Assigned Show", total_quantity=10
        )
        unassigned_event, unassigned_tt = _make_event_and_ticket_type(
            approved_organizer, title="Unassigned Show", total_quantity=10
        )

        pos_account = POSAccount.objects.create(
            user=pos_user,
            organizer=approved_organizer.organizer_profile,
            is_active=True,
        )
        POSAssignment.objects.create(pos_account=pos_account, event=assigned_event)

        other_pos_user = User.objects.create_user(
            email="pos.other@tickethub.test",
            password=TEST_PASSWORD,
            full_name="Other POS",
            role=User.Role.POS,
        )
        other_pos_account = POSAccount.objects.create(
            user=other_pos_user,
            organizer=approved_organizer.organizer_profile,
            is_active=True,
        )
        POSAssignment.objects.create(pos_account=other_pos_account, event=assigned_event)

        pos_client = make_auth_client(pos_user)
        other_pos_client = make_auth_client(other_pos_user)

        # Assigned events list
        events_res = pos_client.get("/api/pos/events/")
        assert events_res.status_code == 200
        assert [e["id"] for e in events_res.json()["results"]] == [assigned_event.id]

        # Selling for unassigned event -> 403
        unassigned_sale = pos_client.post(
            "/api/pos/sales/",
            {
                "event_id": unassigned_event.id,
                "items": [{"ticket_type_id": unassigned_tt.id, "quantity": 1}],
            },
            format="json",
        )
        assert unassigned_sale.status_code == 403

        # Selling for assigned event -> 201 CASH + POS + CONFIRMED + Tickets
        sale_res = pos_client.post(
            "/api/pos/sales/",
            {
                "event_id": assigned_event.id,
                "items": [{"ticket_type_id": assigned_tt.id, "quantity": 2}],
            },
            format="json",
        )
        assert sale_res.status_code == 201
        sale_data = sale_res.json()
        assert sale_data["channel"] == Booking.Channel.POS
        assert sale_data["status"] == Booking.Status.CONFIRMED
        assert sale_data["pos_user"] == pos_user.id
        assert sale_data["total_amount"] == "300.00"
        assert sale_data["payments"][0]["method"] == Payment.Method.CASH
        assert sale_data["payments"][0]["status"] == Payment.Status.SUCCESS
        assert len(sale_data["tickets"]) == 2

        # Other POS cannot see this POS account's sales
        assert pos_client.get("/api/pos/sales/").json()["count"] == 1
        assert other_pos_client.get("/api/pos/sales/").json()["count"] == 0

        # Organizer sees POS sales for their events
        org_client = make_auth_client(approved_organizer)
        assert org_client.get("/api/pos/sales/").json()["count"] == 1

        # POS cannot access online bookings list
        assert pos_client.get("/api/bookings/").status_code == 403


@pytest.mark.django_db
class TestScannerValidationAndAttendance:
    def test_all_scanner_validation_outcomes_and_attendance(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
        pos_user: User,
        scanner_user: User,
    ) -> None:
        event_a, tt_a = _make_event_and_ticket_type(
            approved_organizer, title="Event A", total_quantity=10
        )
        event_b, tt_b = _make_event_and_ticket_type(
            approved_organizer, title="Event B", total_quantity=10
        )
        event_c, tt_c = _make_event_and_ticket_type(
            approved_organizer, title="Event C (Unassigned)", total_quantity=10
        )

        scanner_account = ScannerAccount.objects.create(
            user=scanner_user,
            organizer=approved_organizer.organizer_profile,
            is_active=True,
        )
        ScannerAssignment.objects.create(scanner_account=scanner_account, event=event_a)
        ScannerAssignment.objects.create(scanner_account=scanner_account, event=event_b)

        # Create POS tickets for event_a, event_b, and event_c
        pos_account = POSAccount.objects.create(
            user=pos_user,
            organizer=approved_organizer.organizer_profile,
            is_active=True,
        )
        for ev in (event_a, event_b, event_c):
            POSAssignment.objects.create(pos_account=pos_account, event=ev)

        pos_client = make_auth_client(pos_user)
        sale_a = pos_client.post(
            "/api/pos/sales/",
            {"event_id": event_a.id, "items": [{"ticket_type_id": tt_a.id, "quantity": 2}]},
            format="json",
        ).json()
        sale_b = pos_client.post(
            "/api/pos/sales/",
            {"event_id": event_b.id, "items": [{"ticket_type_id": tt_b.id, "quantity": 1}]},
            format="json",
        ).json()
        sale_c = pos_client.post(
            "/api/pos/sales/",
            {"event_id": event_c.id, "items": [{"ticket_type_id": tt_c.id, "quantity": 1}]},
            format="json",
        ).json()

        ticket_a1 = sale_a["tickets"][0]
        ticket_a2 = sale_a["tickets"][1]
        ticket_b = sale_b["tickets"][0]
        ticket_c = sale_c["tickets"][0]

        scanner_client = make_auth_client(scanner_user)

        # 1. NOT_FOUND
        r_missing = scanner_client.post(
            "/api/tickets/validate/",
            {"ticket_identifier": "NON-EXISTENT-TOKEN"},
            format="json",
        )
        assert r_missing.status_code == 404
        assert r_missing.json()["result"] == "NOT_FOUND"

        # 2. NOT_ASSIGNED (event_c)
        r_unassigned = scanner_client.post(
            "/api/tickets/validate/",
            {"ticket_identifier": ticket_c["qr_token"]},
            format="json",
        )
        assert r_unassigned.status_code == 403
        assert r_unassigned.json()["result"] == "NOT_ASSIGNED"

        # 3. WRONG_EVENT (ticket_b scanned with event_id=event_a)
        r_wrong = scanner_client.post(
            "/api/tickets/validate/",
            {"ticket_identifier": ticket_b["qr_token"], "event_id": event_a.id},
            format="json",
        )
        assert r_wrong.status_code == 409
        assert r_wrong.json()["result"] == "WRONG_EVENT"

        # 4. VALID (by qr_token)
        r_valid = scanner_client.post(
            "/api/tickets/validate/",
            {"ticket_identifier": ticket_a1["qr_token"], "event_id": event_a.id},
            format="json",
        )
        assert r_valid.status_code == 200
        assert r_valid.json()["result"] == "VALID"
        assert r_valid.json()["ticket"]["event_name"] == "Event A"
        assert "price" not in r_valid.json()["ticket"]

        # 5. ALREADY_USED (scanning same ticket again by ticket_number)
        r_dup = scanner_client.post(
            "/api/tickets/validate/",
            {"ticket_identifier": ticket_a1["ticket_number"]},
            format="json",
        )
        assert r_dup.status_code == 409
        assert r_dup.json()["result"] == "ALREADY_USED"
        assert r_dup.json()["check_in"]["scanner_email"] == scanner_user.email

        # 6. TICKET_CANCELLED
        Ticket.objects.filter(pk=ticket_a2["id"]).update(status=Ticket.Status.CANCELLED)
        r_tcancel = scanner_client.post(
            "/api/tickets/validate/",
            {"ticket_identifier": ticket_a2["qr_token"]},
            format="json",
        )
        assert r_tcancel.status_code == 409
        assert r_tcancel.json()["result"] == "TICKET_CANCELLED"

        # 7. EVENT_CANCELLED
        Event.objects.filter(pk=event_b.id).update(status=Event.Status.CANCELLED)
        r_ecancel = scanner_client.post(
            "/api/tickets/validate/",
            {"ticket_identifier": ticket_b["qr_token"]},
            format="json",
        )
        assert r_ecancel.status_code == 409
        assert r_ecancel.json()["result"] == "EVENT_CANCELLED"

        # Scanner events & attendance endpoints
        ev_list = scanner_client.get("/api/scanner/events/")
        assert ev_list.status_code == 200
        assert len(ev_list.json()["results"]) == 2

        att_res = scanner_client.get(f"/api/scanner/events/{event_a.id}/attendance/")
        assert att_res.status_code == 200
        assert att_res.json()["summary"] == {
            "total_tickets_sold": 2,
            "checked_in_count": 1,
            "remaining_to_check_in": 1,
        }
        assert len(att_res.json()["check_ins"]) == 1

        # Unassigned event attendance -> 404
        assert (
            scanner_client.get(f"/api/scanner/events/{event_c.id}/attendance/").status_code
            == 404
        )

        # Organizer stats endpoint
        org_client = make_auth_client(approved_organizer)
        stats_res = org_client.get(f"/api/organizer/events/{event_a.id}/stats/")
        assert stats_res.status_code == 200
        assert stats_res.json()["pos_sold"] == 2
        assert stats_res.json()["online_sold"] == 0
        assert stats_res.json()["checked_in_count"] == 1

        # Scanner blocked from POS sales and price edits
        assert (
            scanner_client.post(
                "/api/pos/sales/",
                {"event_id": event_a.id, "items": [{"ticket_type_id": tt_a.id, "quantity": 1}]},
                format="json",
            ).status_code
            == 403
        )
        assert (
            scanner_client.patch(
                f"/api/events/{event_a.id}/ticket-types/{tt_a.id}/",
                {"price": "1.00"},
                format="json",
            ).status_code
            == 403
        )


@pytest.mark.django_db(transaction=True)
class TestStaffAndScannerConcurrency:
    def test_concurrent_checkin_only_one_succeeds(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        pos_user: User,
        scanner_user: User,
    ) -> None:
        event, tt = _make_event_and_ticket_type(approved_organizer, total_quantity=10)
        pos_account = POSAccount.objects.create(
            user=pos_user, organizer=approved_organizer.organizer_profile, is_active=True
        )
        POSAssignment.objects.create(pos_account=pos_account, event=event)
        scanner_account = ScannerAccount.objects.create(
            user=scanner_user, organizer=approved_organizer.organizer_profile, is_active=True
        )
        ScannerAssignment.objects.create(scanner_account=scanner_account, event=event)

        sale = make_auth_client(pos_user).post(
            "/api/pos/sales/",
            {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]},
            format="json",
        ).json()
        qr_token = sale["tickets"][0]["qr_token"]

        def attempt_scan(_: int) -> tuple[int, str]:
            try:
                c = make_auth_client(scanner_user)
                res = c.post(
                    "/api/tickets/validate/",
                    {"ticket_identifier": qr_token},
                    format="json",
                )
                return res.status_code, res.json()["result"]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=6) as pool:
            outcomes = list(pool.map(attempt_scan, range(6)))

        assert outcomes.count((200, "VALID")) == 1
        assert outcomes.count((409, "ALREADY_USED")) == 5
        assert CheckIn.objects.filter(event=event).count() == 1

    def test_shared_inventory_concurrency_between_online_and_pos(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
        pos_user: User,
    ) -> None:
        event, tt = _make_event_and_ticket_type(approved_organizer, total_quantity=4)
        pos_account = POSAccount.objects.create(
            user=pos_user, organizer=approved_organizer.organizer_profile, is_active=True
        )
        POSAssignment.objects.create(pos_account=pos_account, event=event)

        def worker(idx: int) -> int:
            try:
                if idx % 2 == 0:
                    c = make_auth_client(attendee_user)
                    res = c.post(
                        "/api/bookings/",
                        {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]},
                        format="json",
                    )
                else:
                    c = make_auth_client(pos_user)
                    res = c.post(
                        "/api/pos/sales/",
                        {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]},
                        format="json",
                    )
                return res.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(worker, range(8)))

        assert statuses.count(201) == 4
        assert statuses.count(409) == 4
        tt.refresh_from_db()
        assert tt.sold_quantity == 4
        assert Booking.objects.filter(event=event).count() == 4
