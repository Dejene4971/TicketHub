"""Phase 2 tests for events, ticket types, filtering, ownership, and validation."""

from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.events.models import Event, TicketType


def _future_event_payload(**overrides: object) -> dict[str, object]:
    now = timezone.now()
    payload: dict[str, object] = {
        "title": "Addis Tech Summit",
        "description": "Annual engineering conference",
        "category": Event.Category.CONFERENCE,
        "venue": "Skylight Convention Center",
        "starts_at": (now + timedelta(days=10)).isoformat(),
        "ends_at": (now + timedelta(days=10, hours=6)).isoformat(),
    }
    payload.update(overrides)
    return payload


def _ticket_type_payload(**overrides: object) -> dict[str, object]:
    now = timezone.now()
    payload: dict[str, object] = {
        "name": "Regular",
        "price": "250.00",
        "total_quantity": 100,
        "sale_start": (now - timedelta(hours=1)).isoformat(),
        "sale_end": (now + timedelta(days=9)).isoformat(),
        "max_per_purchase": 5,
    }
    payload.update(overrides)
    return payload


@pytest.mark.django_db
class TestEventLifecycleAndOwnership:
    def test_organizer_create_update_publish_cancel_own_event(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        second_approved_organizer: User,
    ) -> None:
        org_client = make_auth_client(approved_organizer)

        # Create event (attempting to spoof organizer field must be ignored)
        payload = _future_event_payload(organizer=second_approved_organizer.organizer_profile.id)
        create_res = org_client.post("/api/events/", payload, format="json")
        assert create_res.status_code == 201
        event_data = create_res.json()
        event_id = event_data["id"]
        assert event_data["status"] == Event.Status.DRAFT
        assert event_data["organizer_id"] == approved_organizer.organizer_profile.id

        # Cannot publish without ticket types
        pub_empty = org_client.post(f"/api/events/{event_id}/publish/")
        assert pub_empty.status_code == 400
        assert pub_empty.json()["error"]["code"] == "NO_TICKET_TYPES"

        # Add ticket type
        tt_res = org_client.post(
            f"/api/events/{event_id}/ticket-types/",
            _ticket_type_payload(),
            format="json",
        )
        assert tt_res.status_code == 201
        assert tt_res.json()["sale_status"] == "EVENT_NOT_PUBLISHED"
        assert tt_res.json()["is_on_sale"] is False

        # Publish event
        pub_res = org_client.post(f"/api/events/{event_id}/publish/")
        assert pub_res.status_code == 200
        assert pub_res.json()["status"] == Event.Status.PUBLISHED

        # Update event
        patch_res = org_client.patch(
            f"/api/events/{event_id}/",
            {"title": "Addis Tech Summit 2026"},
            format="json",
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["title"] == "Addis Tech Summit 2026"

        # Cancel event
        cancel_res = org_client.post(f"/api/events/{event_id}/cancel/")
        assert cancel_res.status_code == 200
        assert cancel_res.json()["status"] == Event.Status.CANCELLED

        # Cancelled event cannot be edited
        edit_cancelled = org_client.patch(
            f"/api/events/{event_id}/",
            {"title": "Should Fail"},
            format="json",
        )
        assert edit_cancelled.status_code == 409
        assert edit_cancelled.json()["error"]["code"] == "EVENT_CANCELLED"

    def test_organizer_cannot_access_or_modify_another_organizers_event(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        second_approved_organizer: User,
    ) -> None:
        owner_client = make_auth_client(approved_organizer)
        other_client = make_auth_client(second_approved_organizer)

        draft_event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Private Draft",
            description="Draft details",
            category=Event.Category.CONCERT,
            venue="Hall A",
            starts_at=timezone.now() + timedelta(days=5),
            ends_at=timezone.now() + timedelta(days=5, hours=3),
            status=Event.Status.DRAFT,
        )
        tt = TicketType.objects.create(
            event=draft_event,
            name="VIP",
            price=Decimal("500.00"),
            total_quantity=20,
            sale_start=timezone.now(),
            sale_end=timezone.now() + timedelta(days=4),
            max_per_purchase=4,
        )

        # Other organizer gets 404 (out of scope) on draft detail and all mutations
        assert other_client.get(f"/api/events/{draft_event.id}/").status_code == 404
        assert (
            other_client.patch(
                f"/api/events/{draft_event.id}/",
                {"title": "Hijack"},
                format="json",
            ).status_code
            == 404
        )
        assert other_client.post(f"/api/events/{draft_event.id}/publish/").status_code == 404
        assert other_client.post(f"/api/events/{draft_event.id}/cancel/").status_code == 404
        assert (
            other_client.post(
                f"/api/events/{draft_event.id}/ticket-types/",
                _ticket_type_payload(name="General"),
                format="json",
            ).status_code
            == 404
        )
        assert (
            other_client.patch(
                f"/api/events/{draft_event.id}/ticket-types/{tt.id}/",
                {"price": "1.00"},
                format="json",
            ).status_code
            == 404
        )

        # Owner still sees and modifies it normally
        assert owner_client.get(f"/api/events/{draft_event.id}/").status_code == 200

    def test_unauthorized_roles_blocked_from_event_and_price_mutations(
        self,
        api_client: APIClient,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        pending_organizer: User,
        attendee_user: User,
        pos_user: User,
        scanner_user: User,
    ) -> None:
        event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Live Concert",
            description="Music night",
            category=Event.Category.CONCERT,
            venue="Stadium",
            starts_at=timezone.now() + timedelta(days=3),
            ends_at=timezone.now() + timedelta(days=3, hours=4),
            status=Event.Status.PUBLISHED,
        )
        tt = TicketType.objects.create(
            event=event,
            name="Regular",
            price=Decimal("300.00"),
            total_quantity=50,
            sale_start=timezone.now() - timedelta(hours=1),
            sale_end=timezone.now() + timedelta(days=2),
            max_per_purchase=5,
        )

        # Anonymous gets 401 on mutations
        assert api_client.post("/api/events/", _future_event_payload(), format="json").status_code == 401
        assert (
            api_client.patch(
                f"/api/events/{event.id}/ticket-types/{tt.id}/",
                {"price": "0.00"},
                format="json",
            ).status_code
            == 401
        )

        # Non-approved organizer and non-organizer roles get 403
        for user in (pending_organizer, attendee_user, pos_user, scanner_user):
            client = make_auth_client(user)
            assert client.post("/api/events/", _future_event_payload(), format="json").status_code == 403
            assert (
                client.patch(
                    f"/api/events/{event.id}/ticket-types/{tt.id}/",
                    {"price": "10.00"},
                    format="json",
                ).status_code
                == 403
            )


@pytest.mark.django_db
class TestEventListingSearchFilterPagination:
    def test_public_listing_shows_published_only_and_supports_search_filters_pagination(
        self,
        api_client: APIClient,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
        admin_user: User,
    ) -> None:
        now = timezone.now()
        pub_concert = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Jazz Night Addis",
            description="Live jazz",
            category=Event.Category.CONCERT,
            venue="Ghion",
            starts_at=now + timedelta(days=2),
            ends_at=now + timedelta(days=2, hours=3),
            status=Event.Status.PUBLISHED,
        )
        TicketType.objects.create(
            event=pub_concert,
            name="Early Bird",
            price=Decimal("150.00"),
            total_quantity=30,
            sold_quantity=5,
            sale_start=now - timedelta(days=1),
            sale_end=now + timedelta(days=1),
            max_per_purchase=5,
        )
        TicketType.objects.create(
            event=pub_concert,
            name="VIP",
            price=Decimal("400.00"),
            total_quantity=20,
            sold_quantity=2,
            sale_start=now - timedelta(days=1),
            sale_end=now + timedelta(days=1),
            max_per_purchase=5,
        )

        pub_sports = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="City Marathon",
            description="10K run",
            category=Event.Category.SPORTS,
            venue="Meskel Square",
            starts_at=now + timedelta(days=15),
            ends_at=now + timedelta(days=15, hours=5),
            status=Event.Status.PUBLISHED,
        )
        Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Hidden Draft Event",
            description="Not published",
            category=Event.Category.WORKSHOP,
            venue="Lab",
            starts_at=now + timedelta(days=5),
            ends_at=now + timedelta(days=5, hours=2),
            status=Event.Status.DRAFT,
        )
        Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Cancelled Expo",
            description="Cancelled",
            category=Event.Category.CONFERENCE,
            venue="Hall",
            starts_at=now + timedelta(days=7),
            ends_at=now + timedelta(days=7, hours=2),
            status=Event.Status.CANCELLED,
        )

        # Public listing shows only the 2 published events
        res = api_client.get("/api/events/")
        assert res.status_code == 200
        data = res.json()
        assert data["count"] == 2
        titles = {item["title"] for item in data["results"]}
        assert titles == {"Jazz Night Addis", "City Marathon"}

        # Availability summary check on Jazz Night
        jazz_item = next(i for i in data["results"] if i["id"] == pub_concert.id)
        assert jazz_item["total_remaining"] == 43  # (30-5) + (20-2)
        assert jazz_item["min_price"] == "150.00"

        # Search by title
        search_res = api_client.get("/api/events/?search=Jazz")
        assert search_res.status_code == 200
        assert search_res.json()["count"] == 1

        # Filter by category
        cat_res = api_client.get(f"/api/events/?category={Event.Category.SPORTS}")
        assert cat_res.status_code == 200
        assert cat_res.json()["count"] == 1
        assert cat_res.json()["results"][0]["id"] == pub_sports.id

        # Filter by date range
        date_res = api_client.get(
            "/api/events/",
            {"starts_before": (now + timedelta(days=5)).isoformat()},
        )
        assert date_res.status_code == 200
        assert date_res.json()["count"] == 1

        # Pagination
        page_res = api_client.get("/api/events/?page_size=1&page=2")
        assert page_res.status_code == 200
        assert len(page_res.json()["results"]) == 1
        assert page_res.json()["count"] == 2

        # Organizer sees all 4 own events on /api/organizer/events/ and ?scope=mine
        org_client = make_auth_client(approved_organizer)
        assert org_client.get("/api/organizer/events/").json()["count"] == 4
        assert org_client.get("/api/events/?scope=mine").json()["count"] == 4

        # Admin sees all 4 events on /api/admin/events/
        admin_client = make_auth_client(admin_user)
        assert admin_client.get("/api/admin/events/").json()["count"] == 4
        assert org_client.get("/api/admin/events/").status_code == 403


@pytest.mark.django_db
class TestTicketTypeValidation:
    def test_ticket_type_validation_rules(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
    ) -> None:
        client = make_auth_client(approved_organizer)
        now = timezone.now()
        event = Event.objects.create(
            organizer=approved_organizer.organizer_profile,
            title="Workshop",
            description="Hands-on",
            category=Event.Category.WORKSHOP,
            venue="Hub",
            starts_at=now + timedelta(days=5),
            ends_at=now + timedelta(days=5, hours=4),
            status=Event.Status.PUBLISHED,
        )

        # Negative price
        res_neg = client.post(
            f"/api/events/{event.id}/ticket-types/",
            _ticket_type_payload(price="-10.00"),
            format="json",
        )
        assert res_neg.status_code == 400

        # Invalid sale window
        res_window = client.post(
            f"/api/events/{event.id}/ticket-types/",
            _ticket_type_payload(
                sale_start=(now + timedelta(days=2)).isoformat(),
                sale_end=(now + timedelta(days=1)).isoformat(),
            ),
            format="json",
        )
        assert res_window.status_code == 400

        # max_per_purchase > total_quantity
        res_max = client.post(
            f"/api/events/{event.id}/ticket-types/",
            _ticket_type_payload(total_quantity=5, max_per_purchase=10),
            format="json",
        )
        assert res_max.status_code == 400

        # Valid creation
        ok_res = client.post(
            f"/api/events/{event.id}/ticket-types/",
            _ticket_type_payload(name="Standard", total_quantity=10, max_per_purchase=5),
            format="json",
        )
        assert ok_res.status_code == 201
        tt_id = ok_res.json()["id"]
        assert ok_res.json()["is_on_sale"] is True
        assert ok_res.json()["sale_status"] == "ON_SALE"

        # Duplicate name in same event
        dup_res = client.post(
            f"/api/events/{event.id}/ticket-types/",
            _ticket_type_payload(name="standard"),
            format="json",
        )
        assert dup_res.status_code == 400

        # Simulate sold tickets and verify quantity below sold + delete blocked
        TicketType.objects.filter(pk=tt_id).update(sold_quantity=4)
        below_sold = client.patch(
            f"/api/events/{event.id}/ticket-types/{tt_id}/",
            {"total_quantity": 3},
            format="json",
        )
        assert below_sold.status_code == 400

        del_with_sales = client.delete(f"/api/events/{event.id}/ticket-types/{tt_id}/")
        assert del_with_sales.status_code == 409
        assert del_with_sales.json()["error"]["code"] == "TICKET_TYPE_HAS_SALES"

    def test_event_image_upload_validation(
        self,
        make_auth_client: Callable[[User], APIClient],
        approved_organizer: User,
    ) -> None:
        client = make_auth_client(approved_organizer)
        bad_file = SimpleUploadedFile(
            "notes.txt",
            b"not an image",
            content_type="text/plain",
        )
        payload = _future_event_payload(image=bad_file)
        res = client.post("/api/events/", payload, format="multipart")
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "VALIDATION_ERROR"
