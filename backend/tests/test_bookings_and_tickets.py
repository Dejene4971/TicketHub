"""Phase 3 tests for online bookings, simulated payments, tickets, QR/PDF, and concurrency."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
import io

from PIL import Image
import pytest
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.bookings.models import Booking, Payment
from apps.bookings.services import release_expired_pending_bookings
from apps.events.models import Event, TicketType
from apps.tickets.models import Ticket


def _create_published_event_with_types(
    organizer_user: User,
    *,
    regular_qty: int = 20,
    vip_qty: int = 10,
    max_per_purchase: int = 5,
) -> tuple[Event, TicketType, TicketType]:
    now = timezone.now()
    event = Event.objects.create(
        organizer=organizer_user.organizer_profile,
        title="Addis Music Festival",
        description="Live outdoor concert",
        category=Event.Category.CONCERT,
        venue="Millennium Hall",
        starts_at=now + timedelta(days=7),
        ends_at=now + timedelta(days=7, hours=5),
        status=Event.Status.PUBLISHED,
    )
    regular = TicketType.objects.create(
        event=event,
        name="Regular",
        price=Decimal("250.50"),
        total_quantity=regular_qty,
        sale_start=now - timedelta(hours=2),
        sale_end=now + timedelta(days=6),
        max_per_purchase=max_per_purchase,
    )
    vip = TicketType.objects.create(
        event=event,
        name="VIP",
        price=Decimal("750.00"),
        total_quantity=vip_qty,
        sale_start=now - timedelta(hours=2),
        sale_end=now + timedelta(days=6),
        max_per_purchase=max_per_purchase,
    )
    return event, regular, vip


@pytest.mark.django_db
class TestOnlineBookingAndPaymentFlow:
    def test_booking_calculates_server_total_and_ignores_client_tampering(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        event, regular, vip = _create_published_event_with_types(approved_organizer)
        client = make_auth_client(attendee_user)

        res = client.post(
            "/api/bookings/",
            {
                "event_id": event.id,
                "total_amount": "0.01",
                "status": "CONFIRMED",
                "channel": "POS",
                "items": [
                    {"ticket_type_id": regular.id, "quantity": 2, "unit_price": "0.00"},
                    {"ticket_type_id": vip.id, "quantity": 1, "unit_price": "1.00"},
                ],
            },
            format="json",
        )
        assert res.status_code == 201
        data = res.json()
        # Server total: 2 * 250.50 + 1 * 750.00 = 1251.00
        assert data["total_amount"] == "1251.00"
        assert data["status"] == Booking.Status.PENDING
        assert data["channel"] == Booking.Channel.ONLINE

        # Subsequent price change does not alter existing booking snapshot
        regular.price = Decimal("999.00")
        regular.save(update_fields=["price"])
        detail = client.get(f"/api/bookings/{data['id']}/").json()
        assert detail["total_amount"] == "1251.00"

    def test_booking_validation_limits_and_windows(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        now = timezone.now()
        event, regular, vip = _create_published_event_with_types(
            approved_organizer, regular_qty=3, max_per_purchase=2
        )
        closed_tt = TicketType.objects.create(
            event=event,
            name="Future Tier",
            price=Decimal("100.00"),
            total_quantity=10,
            sale_start=now + timedelta(days=1),
            sale_end=now + timedelta(days=2),
            max_per_purchase=5,
        )
        draft_event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Draft Event",
            description="Not live",
            category=Event.Category.OTHER,
            venue="Room 1",
            starts_at=now + timedelta(days=3),
            ends_at=now + timedelta(days=3, hours=2),
            status=Event.Status.DRAFT,
        )
        cancelled_event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Cancelled Event",
            description="Cancelled",
            category=Event.Category.OTHER,
            venue="Room 2",
            starts_at=now + timedelta(days=3),
            ends_at=now + timedelta(days=3, hours=2),
            status=Event.Status.CANCELLED,
        )

        client = make_auth_client(attendee_user)

        # Exceeds max_per_purchase
        r_max = client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": regular.id, "quantity": 3}]},
            format="json",
        )
        assert r_max.status_code == 400
        assert r_max.json()["error"]["code"] == "EXCEEDS_MAX_PER_PURCHASE"

        # Outside sale window
        r_window = client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": closed_tt.id, "quantity": 1}]},
            format="json",
        )
        assert r_window.status_code == 400
        assert r_window.json()["error"]["code"] == "SALE_WINDOW_CLOSED"

        # Draft & cancelled events blocked
        r_draft = client.post(
            "/api/bookings/",
            {"event_id": draft_event.id, "items": [{"ticket_type_id": regular.id, "quantity": 1}]},
            format="json",
        )
        assert r_draft.status_code == 400

        r_cancelled = client.post(
            "/api/bookings/",
            {"event_id": cancelled_event.id, "items": [{"ticket_type_id": regular.id, "quantity": 1}]},
            format="json",
        )
        assert r_cancelled.status_code == 409

        # Consume 2, leaving 1; requesting 2 hits INSUFFICIENT_INVENTORY
        assert (
            client.post(
                "/api/bookings/",
                {"event_id": event.id, "items": [{"ticket_type_id": regular.id, "quantity": 2}]},
                format="json",
            ).status_code
            == 201
        )
        r_insufficient = client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": regular.id, "quantity": 2}]},
            format="json",
        )
        assert r_insufficient.status_code == 409
        assert r_insufficient.json()["error"]["code"] == "INSUFFICIENT_INVENTORY"

    def test_payment_success_generates_tickets_qr_pdf_and_is_idempotent(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        event, regular, vip = _create_published_event_with_types(approved_organizer)
        client = make_auth_client(attendee_user)

        booking_res = client.post(
            "/api/bookings/",
            {
                "event_id": event.id,
                "items": [
                    {"ticket_type_id": regular.id, "quantity": 2},
                    {"ticket_type_id": vip.id, "quantity": 1},
                ],
            },
            format="json",
        )
        booking_id = booking_res.json()["id"]

        # Initiate payment twice -> same payment returned, no duplicates
        pay_1 = client.post(f"/api/bookings/{booking_id}/payments/")
        assert pay_1.status_code == 201
        pay_2 = client.post(f"/api/bookings/{booking_id}/payments/")
        assert pay_2.status_code == 200
        assert pay_1.json()["id"] == pay_2.json()["id"]
        assert Payment.objects.filter(booking_id=booking_id).count() == 1

        payment_id = pay_1.json()["id"]

        # Simulate success
        sim_1 = client.post(
            f"/api/payments/{payment_id}/simulate/",
            {"result": "success"},
            format="json",
        )
        assert sim_1.status_code == 200
        assert sim_1.json()["already_processed"] is False
        assert sim_1.json()["payment"]["status"] == Payment.Status.SUCCESS
        assert sim_1.json()["booking"]["status"] == Booking.Status.CONFIRMED
        tickets = sim_1.json()["booking"]["tickets"]
        assert len(tickets) == 3

        # Unique QR tokens with no personal or payment data
        qr_tokens = [t["qr_token"] for t in tickets]
        assert len(set(qr_tokens)) == 3
        for token in qr_tokens:
            assert attendee_user.email not in token
            assert "1251" not in token

        # Sequential duplicate simulation returns idempotently without extra tickets
        sim_2 = client.post(
            f"/api/payments/{payment_id}/simulate/",
            {"result": "success"},
            format="json",
        )
        assert sim_2.status_code == 200
        assert sim_2.json()["already_processed"] is True
        assert sim_2.json()["code"] == "PAYMENT_ALREADY_PROCESSED"
        assert Ticket.objects.filter(event=event).count() == 3

        # QR PNG and PDF downloads work
        ticket_id = tickets[0]["id"]
        qr_res = client.get(f"/api/tickets/{ticket_id}/qr/")
        assert qr_res.status_code == 200
        assert qr_res["Content-Type"] == "image/png"
        img = Image.open(io.BytesIO(qr_res.content))
        assert img.format == "PNG"

        pdf_res = client.get(f"/api/tickets/{ticket_id}/download/")
        assert pdf_res.status_code == 200
        assert pdf_res["Content-Type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-")

    def test_payment_failure_releases_inventory_and_creates_no_tickets(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        event, regular, _ = _create_published_event_with_types(
            approved_organizer, regular_qty=5
        )
        client = make_auth_client(attendee_user)

        booking_id = client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": regular.id, "quantity": 3}]},
            format="json",
        ).json()["id"]

        regular.refresh_from_db()
        assert regular.sold_quantity == 3

        payment_id = client.post(f"/api/bookings/{booking_id}/payments/").json()["id"]
        sim_fail = client.post(
            f"/api/payments/{payment_id}/simulate/",
            {"result": "failure"},
            format="json",
        )
        assert sim_fail.status_code == 200
        assert sim_fail.json()["payment"]["status"] == Payment.Status.FAILED
        assert sim_fail.json()["booking"]["status"] == Booking.Status.FAILED

        regular.refresh_from_db()
        assert regular.sold_quantity == 0
        assert Ticket.objects.filter(event=event).count() == 0

    def test_unauthorized_access_to_bookings_payments_and_tickets(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        second_approved_organizer: User,
        attendee_user: User,
        second_attendee_user: User,
        scanner_user: User,
    ) -> None:
        event, regular, _ = _create_published_event_with_types(approved_organizer)
        client_a = make_auth_client(attendee_user)
        client_b = make_auth_client(second_attendee_user)

        booking_id = client_a.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": regular.id, "quantity": 1}]},
            format="json",
        ).json()["id"]
        payment_id = client_a.post(f"/api/bookings/{booking_id}/payments/").json()["id"]
        sim_res = client_a.post(
            f"/api/payments/{payment_id}/simulate/",
            {"result": "success"},
            format="json",
        )
        ticket_id = sim_res.json()["booking"]["tickets"][0]["id"]

        # Attendee B receives 404 on Attendee A's booking, payment, and tickets
        assert client_b.get(f"/api/bookings/{booking_id}/").status_code == 404
        assert client_b.post(f"/api/bookings/{booking_id}/payments/").status_code == 404
        assert (
            client_b.post(
                f"/api/payments/{payment_id}/simulate/",
                {"result": "success"},
                format="json",
            ).status_code
            == 404
        )
        assert client_b.get(f"/api/tickets/{ticket_id}/").status_code == 404
        assert client_b.get(f"/api/tickets/{ticket_id}/qr/").status_code == 404
        assert client_b.get(f"/api/tickets/{ticket_id}/download/").status_code == 404

        # Other organizer gets 404; owning organizer gets 200
        other_org_client = make_auth_client(second_approved_organizer)
        own_org_client = make_auth_client(approved_organizer)
        assert other_org_client.get(f"/api/bookings/{booking_id}/").status_code == 404
        assert own_org_client.get(f"/api/bookings/{booking_id}/").status_code == 200
        assert own_org_client.get(f"/api/tickets/{ticket_id}/").status_code == 200

        # Scanner blocked from bookings & tickets list endpoints
        scanner_client = make_auth_client(scanner_user)
        assert scanner_client.get("/api/bookings/").status_code == 403
        assert scanner_client.get("/api/tickets/").status_code == 403

    def test_release_expired_pending_bookings_command_helper(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        event, regular, _ = _create_published_event_with_types(
            approved_organizer, regular_qty=10
        )
        client = make_auth_client(attendee_user)
        booking_id = client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": regular.id, "quantity": 4}]},
            format="json",
        ).json()["id"]

        Booking.objects.filter(pk=booking_id).update(
            created_at=timezone.now() - timedelta(minutes=45)
        )
        released = release_expired_pending_bookings(older_than_minutes=30)
        assert released == 1

        regular.refresh_from_db()
        assert regular.sold_quantity == 0
        assert Booking.objects.get(pk=booking_id).status == Booking.Status.CANCELLED


@pytest.mark.django_db(transaction=True)
class TestBookingAndPaymentConcurrency:
    def test_concurrent_bookings_never_oversell(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        event, regular, _ = _create_published_event_with_types(
            approved_organizer, regular_qty=3, max_per_purchase=1
        )

        def attempt_booking(_: int) -> int:
            try:
                client = make_auth_client(attendee_user)
                res = client.post(
                    "/api/bookings/",
                    {
                        "event_id": event.id,
                        "items": [{"ticket_type_id": regular.id, "quantity": 1}],
                    },
                    format="json",
                )
                return res.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(attempt_booking, range(8)))

        assert statuses.count(201) == 3
        assert statuses.count(409) == 5

        regular.refresh_from_db()
        assert regular.sold_quantity == 3
        assert regular.sold_quantity <= regular.total_quantity

    def test_concurrent_payment_simulation_is_idempotent(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
    ) -> None:
        event, regular, _ = _create_published_event_with_types(
            approved_organizer, regular_qty=10
        )
        client = make_auth_client(attendee_user)
        booking_id = client.post(
            "/api/bookings/",
            {"event_id": event.id, "items": [{"ticket_type_id": regular.id, "quantity": 2}]},
            format="json",
        ).json()["id"]
        payment_id = client.post(f"/api/bookings/{booking_id}/payments/").json()["id"]

        def attempt_simulate(_: int) -> tuple[int, bool]:
            try:
                thread_client = make_auth_client(attendee_user)
                res = thread_client.post(
                    f"/api/payments/{payment_id}/simulate/",
                    {"result": "success"},
                    format="json",
                )
                return res.status_code, res.json()["already_processed"]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(attempt_simulate, range(5)))

        assert all(code == 200 for code, _ in results)
        processed_flags = [already for _, already in results]
        assert processed_flags.count(False) == 1
        assert processed_flags.count(True) == 4
        assert Payment.objects.filter(booking_id=booking_id, status=Payment.Status.SUCCESS).count() == 1
        assert Ticket.objects.filter(event=event).count() == 2
