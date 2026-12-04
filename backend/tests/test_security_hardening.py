"""Security regression tests covering vulnerability audit fixes."""

from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
import io

from PIL import Image
import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import OrganizerProfile, User
from apps.bookings.throttles import BookingCreateRateThrottle
from apps.events.models import Event, TicketType
from apps.staff.models import POSAccount, POSAssignment, ScannerAccount, ScannerAssignment
from tests.conftest import TEST_PASSWORD


@pytest.mark.django_db
class TestSecurityHardening:
    def test_cross_user_logout_token_revocation_blocked(
        self,
        api_client: APIClient,
        attendee_user: User,
        second_attendee_user: User,
    ) -> None:
        login_a = api_client.post(
            "/api/auth/login/",
            {"email": attendee_user.email, "password": TEST_PASSWORD},
            format="json",
        ).json()
        login_b = api_client.post(
            "/api/auth/login/",
            {"email": second_attendee_user.email, "password": TEST_PASSWORD},
            format="json",
        ).json()

        # Attendee A attempts to blacklist Attendee B's refresh token
        client_a = APIClient()
        client_a.credentials(HTTP_AUTHORIZATION=f"Bearer {login_a['access']}")
        res = client_a.post(
            "/api/auth/logout/",
            {"refresh": login_b["refresh"]},
            format="json",
        )
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "INVALID_TOKEN"

        # Attendee B's refresh token must still work
        refresh_b = api_client.post(
            "/api/auth/token/refresh/",
            {"refresh": login_b["refresh"]},
            format="json",
        )
        assert refresh_b.status_code == 200

    def test_deactivated_user_cannot_refresh_token(
        self,
        api_client: APIClient,
        attendee_user: User,
    ) -> None:
        login_res = api_client.post(
            "/api/auth/login/",
            {"email": attendee_user.email, "password": TEST_PASSWORD},
            format="json",
        ).json()

        attendee_user.is_active = False
        attendee_user.save(update_fields=["is_active"])

        refresh_res = api_client.post(
            "/api/auth/token/refresh/",
            {"refresh": login_res["refresh"]},
            format="json",
        )
        assert refresh_res.status_code == 401
        assert refresh_res.json()["error"]["code"] == "AUTHENTICATION_FAILED"

    def test_rejected_organizer_blocks_pos_and_scanner_operations(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        approved_organizer: User,
        pos_user: User,
        scanner_user: User,
    ) -> None:
        now = timezone.now()
        event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Org Suspend Test",
            description="Details",
            category=Event.Category.CONCERT,
            venue="Hall",
            starts_at=now + timedelta(days=5),
            ends_at=now + timedelta(days=5, hours=4),
            status=Event.Status.PUBLISHED,
        )
        tt = TicketType.objects.create(
            event=event,
            name="Standard",
            price=Decimal("100.00"),
            total_quantity=10,
            sale_start=now - timedelta(hours=1),
            sale_end=now + timedelta(days=4),
            max_per_purchase=5,
        )
        pos_acc = POSAccount.objects.create(
            user=pos_user, organizer=approved_organizer.organizer_profile, is_active=True
        )
        POSAssignment.objects.create(pos_account=pos_acc, event=event)
        scan_acc = ScannerAccount.objects.create(
            user=scanner_user, organizer=approved_organizer.organizer_profile, is_active=True
        )
        ScannerAssignment.objects.create(scanner_account=scan_acc, event=event)

        # Admin rejects the organizer
        admin_client = make_auth_client(admin_user)
        rej = admin_client.post(
            f"/api/admin/organizers/{approved_organizer.organizer_profile.id}/reject/",
            {"note": "Suspended"},
            format="json",
        )
        assert rej.status_code == 200
        assert rej.json()["status"] == OrganizerProfile.Status.REJECTED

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

    def test_spoofed_image_mime_and_gif_rejected_while_valid_png_accepted(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
    ) -> None:
        client = make_auth_client(approved_organizer)
        now = timezone.now()
        base_payload = {
            "title": "Image Security Event",
            "description": "Testing image validation",
            "category": Event.Category.CONCERT,
            "venue": "Hall",
            "starts_at": (now + timedelta(days=5)).isoformat(),
            "ends_at": (now + timedelta(days=5, hours=4)).isoformat(),
        }

        # Spoofed GIF claiming to be image/png
        gif_buf = io.BytesIO()
        Image.new("RGB", (10, 10), color="red").save(gif_buf, format="GIF")
        gif_file = SimpleUploadedFile(
            "spoof.png", gif_buf.getvalue(), content_type="image/png"
        )
        bad_res = client.post(
            "/api/events/", {**base_payload, "image": gif_file}, format="multipart"
        )
        assert bad_res.status_code == 400

        # Valid PNG accepted
        png_buf = io.BytesIO()
        Image.new("RGB", (10, 10), color="blue").save(png_buf, format="PNG")
        png_file = SimpleUploadedFile(
            "cover.png", png_buf.getvalue(), content_type="image/png"
        )
        ok_res = client.post(
            "/api/events/", {**base_payload, "image": png_file}, format="multipart"
        )
        assert ok_res.status_code == 201
        image_url = ok_res.json()["image"]
        assert image_url and "cover.png" not in image_url

    def test_blank_ticket_identifier_and_security_headers_and_staff_sync(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        approved_organizer: User,
        pos_user: User,
        scanner_user: User,
    ) -> None:
        scan_client = make_auth_client(scanner_user)
        blank_res = scan_client.post(
            "/api/tickets/validate/",
            {"ticket_identifier": "   "},
            format="json",
        )
        assert blank_res.status_code == 400
        assert blank_res.json()["error"]["code"] == "VALIDATION_ERROR"

        health_res = scan_client.get("/api/health/")
        assert health_res["X-Content-Type-Options"] == "nosniff"
        assert health_res["X-Frame-Options"] == "DENY"

        # Deactivating POS user via admin syncs POSAccount.is_active
        pos_acc = POSAccount.objects.create(
            user=pos_user, organizer=approved_organizer.organizer_profile, is_active=True
        )
        admin_client = make_auth_client(admin_user)
        patch_res = admin_client.patch(
            f"/api/admin/users/{pos_user.id}/",
            {"is_active": False},
            format="json",
        )
        assert patch_res.status_code == 200
        pos_acc.refresh_from_db()
        assert pos_acc.is_active is False

    def test_booking_creation_rate_throttle_blocks_burst_inventory_hold(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        attendee_user: User,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        cache.clear()
        now = timezone.now()
        event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Throttle Event",
            description="Test",
            category=Event.Category.CONCERT,
            venue="Hall",
            starts_at=now + timedelta(days=2),
            ends_at=now + timedelta(days=2, hours=3),
            status=Event.Status.PUBLISHED,
        )
        tt = TicketType.objects.create(
            event=event,
            name="Regular",
            price=Decimal("100.00"),
            total_quantity=10,
            sale_start=now - timedelta(hours=1),
            sale_end=now + timedelta(days=1),
            max_per_purchase=5,
        )

        monkeypatch.setattr(BookingCreateRateThrottle, "get_rate", lambda self: "1/minute")
        att_client = make_auth_client(attendee_user)
        payload = {"event_id": event.id, "items": [{"ticket_type_id": tt.id, "quantity": 1}]}

        first = att_client.post("/api/bookings/", payload, format="json")
        assert first.status_code == 201

        second = att_client.post("/api/bookings/", payload, format="json")
        assert second.status_code == 429
        assert second.json()["error"]["code"] == "THROTTLED"
        cache.clear()
