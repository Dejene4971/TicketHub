"""Automated end-to-end test covering 100% of API endpoints with valid and invalid payloads."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.common.exceptions import ApplicationError  # noqa: F401
from tests.conftest import TEST_PASSWORD


def _assert_error_envelope(response: Any) -> None:
    content_type = response.get("Content-Type", "")
    if "application/json" in content_type:
        body = response.json()
        assert "error" in body, f"Missing error envelope in {body}"
        assert set(body["error"].keys()) >= {"code", "message", "details"}


@pytest.mark.django_db
def test_all_endpoints_with_valid_and_invalid_data(
    api_client: APIClient,
    make_auth_client: Callable[[User], APIClient],
    admin_user: User,
) -> None:
    """
    Exercise every OpenAPI path + HTTP method with BOTH valid and invalid/unauthorized
    requests, asserting response codes and consistent error envelopes, then verify 100%
    coverage against /api/schema/.
    """
    covered_valid: set[tuple[str, str]] = set()
    covered_invalid: set[tuple[str, str]] = set()

    def call_endpoint(
        client: APIClient,
        method: str,
        template: str,
        *,
        path: str | None = None,
        data: Any = None,
        expected_status: int | tuple[int, ...],
        is_valid: bool,
        fmt: str | None = "json",
    ) -> Any:
        target_path = path or template
        fn = getattr(client, method.lower())
        kwargs: dict[str, Any] = {}
        if method.upper() in {"POST", "PATCH", "PUT"}:
            kwargs["data"] = data if data is not None else {}
            if fmt:
                kwargs["format"] = fmt
        res = fn(target_path, **kwargs)
        allowed = (expected_status,) if isinstance(expected_status, int) else expected_status
        assert res.status_code in allowed, (
            f"{method.upper()} {target_path} returned {res.status_code}, "
            f"expected {allowed}. Body: {getattr(res, 'content', b'')[:300]!r}"
        )
        key = (method.lower(), template)
        if is_valid:
            covered_valid.add(key)
        else:
            _assert_error_envelope(res)
            covered_invalid.add(key)
        return res

    # ------------------------------------------------------------------
    # 1. System & OpenAPI endpoints
    # ------------------------------------------------------------------
    call_endpoint(api_client, "GET", "/api/health/", expected_status=200, is_valid=True)
    call_endpoint(api_client, "POST", "/api/health/", expected_status=405, is_valid=False)

    schema_res = call_endpoint(
        api_client, "GET", "/api/schema/", path="/api/schema/?format=json", expected_status=200, is_valid=True
    )
    schema_paths: dict[str, dict[str, Any]] = schema_res.json()["paths"]
    call_endpoint(api_client, "GET", "/api/docs/", expected_status=200, is_valid=True)

    # ------------------------------------------------------------------
    # 2. Authentication & Registration
    # ------------------------------------------------------------------
    call_endpoint(
        api_client,
        "POST",
        "/api/auth/register/",
        data={"email": "bad@example.com", "password": "123", "full_name": "Weak"},
        expected_status=400,
        is_valid=False,
    )
    reg_res = call_endpoint(
        api_client,
        "POST",
        "/api/auth/register/",
        data={
            "email": "e2e.attendee@tickethub.test",
            "password": TEST_PASSWORD,
            "full_name": "E2E Attendee",
            "role": "ADMIN",  # role injection ignored
        },
        expected_status=201,
        is_valid=True,
    )
    attendee_id = reg_res.json()["id"]
    assert reg_res.json()["role"] == User.Role.ATTENDEE

    call_endpoint(
        api_client,
        "POST",
        "/api/auth/organizer/register/",
        data={"email": "badorg@example.com", "password": TEST_PASSWORD, "full_name": "No Org"},
        expected_status=400,
        is_valid=False,
    )
    org1_reg = call_endpoint(
        api_client,
        "POST",
        "/api/auth/organizer/register/",
        data={
            "email": "e2e.org1@tickethub.test",
            "password": TEST_PASSWORD,
            "full_name": "E2E Org 1",
            "organization_name": "E2E Events 1",
        },
        expected_status=201,
        is_valid=True,
    )
    org1_profile_id = org1_reg.json()["organizer_profile"]["id"]

    org2_reg = call_endpoint(
        api_client,
        "POST",
        "/api/auth/organizer/register/",
        data={
            "email": "e2e.org2@tickethub.test",
            "password": TEST_PASSWORD,
            "full_name": "E2E Org 2",
            "organization_name": "E2E Events 2",
        },
        expected_status=201,
        is_valid=True,
    )
    org2_profile_id = org2_reg.json()["organizer_profile"]["id"]

    # Login (wrong & valid)
    call_endpoint(
        api_client,
        "POST",
        "/api/auth/login/",
        data={"email": "e2e.attendee@tickethub.test", "password": "WrongPassword!9"},
        expected_status=401,
        is_valid=False,
    )
    att_login = call_endpoint(
        api_client,
        "POST",
        "/api/auth/login/",
        data={"email": "e2e.attendee@tickethub.test", "password": TEST_PASSWORD},
        expected_status=200,
        is_valid=True,
    ).json()

    att_client = APIClient()
    att_client.credentials(HTTP_AUTHORIZATION=f"Bearer {att_login['access']}")

    # Refresh token (invalid & valid)
    call_endpoint(
        api_client,
        "POST",
        "/api/auth/token/refresh/",
        data={"refresh": "not.a.jwt"},
        expected_status=401,
        is_valid=False,
    )
    call_endpoint(
        api_client,
        "POST",
        "/api/auth/token/refresh/",
        data={"refresh": att_login["refresh"]},
        expected_status=200,
        is_valid=True,
    )

    # Me & change-password
    call_endpoint(api_client, "GET", "/api/auth/me/", expected_status=401, is_valid=False)
    call_endpoint(att_client, "GET", "/api/auth/me/", expected_status=200, is_valid=True)

    call_endpoint(
        api_client,
        "PATCH",
        "/api/auth/me/",
        data={"full_name": "Anon"},
        expected_status=401,
        is_valid=False,
    )
    call_endpoint(
        att_client,
        "PATCH",
        "/api/auth/me/",
        data={"full_name": "E2E Attendee Updated"},
        expected_status=200,
        is_valid=True,
    )

    call_endpoint(
        att_client,
        "POST",
        "/api/auth/change-password/",
        data={"current_password": "Wrong", "new_password": "NewStrongPassword!999"},
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(
        att_client,
        "POST",
        "/api/auth/change-password/",
        data={"current_password": TEST_PASSWORD, "new_password": "NewStrongPassword!999"},
        expected_status=204,
        is_valid=True,
    )
    # Restore password for convenience & test logout
    att_user = User.objects.get(pk=attendee_id)
    att_user.set_password(TEST_PASSWORD)
    att_user.save(update_fields=["password"])

    call_endpoint(
        att_client,
        "POST",
        "/api/auth/logout/",
        data={"refresh": "invalid-token"},
        expected_status=400,
        is_valid=False,
    )
    # Obtain a fresh login refresh token after rotation
    att_login_2 = call_endpoint(
        api_client,
        "POST",
        "/api/auth/login/",
        data={"email": "e2e.attendee@tickethub.test", "password": TEST_PASSWORD},
        expected_status=200,
        is_valid=True,
    ).json()
    call_endpoint(
        att_client,
        "POST",
        "/api/auth/logout/",
        data={"refresh": att_login_2["refresh"]},
        expected_status=204,
        is_valid=True,
    )

    # ------------------------------------------------------------------
    # 3. Admin Organizers & Users
    # ------------------------------------------------------------------
    admin_client = make_auth_client(admin_user)

    call_endpoint(att_client, "GET", "/api/admin/organizers/", expected_status=403, is_valid=False)
    call_endpoint(admin_client, "GET", "/api/admin/organizers/", expected_status=200, is_valid=True)

    call_endpoint(
        att_client,
        "POST",
        "/api/admin/organizers/{id}/approve/",
        path=f"/api/admin/organizers/{org1_profile_id}/approve/",
        expected_status=403,
        is_valid=False,
    )
    call_endpoint(
        admin_client,
        "POST",
        "/api/admin/organizers/{id}/approve/",
        path=f"/api/admin/organizers/{org1_profile_id}/approve/",
        expected_status=200,
        is_valid=True,
    )

    call_endpoint(
        admin_client,
        "POST",
        "/api/admin/organizers/{id}/reject/",
        path=f"/api/admin/organizers/{org2_profile_id}/reject/",
        data={"note": "Rejected for E2E test"},
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        admin_client,
        "POST",
        "/api/admin/organizers/{id}/reject/",
        path=f"/api/admin/organizers/{org2_profile_id}/reject/",
        data={"note": "Duplicate reject"},
        expected_status=409,
        is_valid=False,
    )

    call_endpoint(att_client, "GET", "/api/admin/users/", expected_status=403, is_valid=False)
    call_endpoint(admin_client, "GET", "/api/admin/users/", expected_status=200, is_valid=True)

    call_endpoint(
        admin_client,
        "PATCH",
        "/api/admin/users/{id}/",
        path=f"/api/admin/users/{admin_user.id}/",
        data={"is_active": False},
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(
        admin_client,
        "PATCH",
        "/api/admin/users/{id}/",
        path=f"/api/admin/users/{attendee_id}/",
        data={"is_active": True},
        expected_status=200,
        is_valid=True,
    )

    # Organizer profile (rejected org2 -> 403; approved org1 -> 200)
    org1_user = User.objects.get(email="e2e.org1@tickethub.test")
    org2_user = User.objects.get(email="e2e.org2@tickethub.test")
    org1_client = make_auth_client(org1_user)
    org2_client = make_auth_client(org2_user)

    call_endpoint(org2_client, "GET", "/api/organizer/profile/", expected_status=403, is_valid=False)
    call_endpoint(org1_client, "GET", "/api/organizer/profile/", expected_status=200, is_valid=True)
    call_endpoint(
        org2_client,
        "PATCH",
        "/api/organizer/profile/",
        data={"organization_name": "Blocked"},
        expected_status=403,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "PATCH",
        "/api/organizer/profile/",
        data={"description": "Updated E2E organizer description"},
        expected_status=200,
        is_valid=True,
    )

    # ------------------------------------------------------------------
    # 4. Events & Ticket Types
    # ------------------------------------------------------------------
    now = timezone.now()
    call_endpoint(
        org1_client,
        "POST",
        "/api/events/",
        data={
            "title": "Bad Dates",
            "description": "Invalid",
            "category": "CONCERT",
            "venue": "Hall",
            "starts_at": (now + timedelta(days=5)).isoformat(),
            "ends_at": (now + timedelta(days=4)).isoformat(),
        },
        expected_status=400,
        is_valid=False,
    )
    ev1_id = call_endpoint(
        org1_client,
        "POST",
        "/api/events/",
        data={
            "title": "E2E Live Concert",
            "description": "Full E2E test event",
            "category": "CONCERT",
            "venue": "Main Arena",
            "starts_at": (now + timedelta(days=10)).isoformat(),
            "ends_at": (now + timedelta(days=10, hours=5)).isoformat(),
        },
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    ev2_id = call_endpoint(
        org1_client,
        "POST",
        "/api/events/",
        data={
            "title": "E2E Cancellable Event",
            "description": "Will be cancelled",
            "category": "OTHER",
            "venue": "Side Hall",
            "starts_at": (now + timedelta(days=12)).isoformat(),
            "ends_at": (now + timedelta(days=12, hours=3)).isoformat(),
        },
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    call_endpoint(
        api_client,
        "GET",
        "/api/events/",
        path="/api/events/?starts_after=invalid-datetime",
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(api_client, "GET", "/api/events/", expected_status=200, is_valid=True)

    call_endpoint(att_client, "GET", "/api/organizer/events/", expected_status=403, is_valid=False)
    call_endpoint(org1_client, "GET", "/api/organizer/events/", expected_status=200, is_valid=True)

    call_endpoint(org1_client, "GET", "/api/admin/events/", expected_status=403, is_valid=False)
    call_endpoint(admin_client, "GET", "/api/admin/events/", expected_status=200, is_valid=True)

    # Draft detail blocked for attendee (404), visible to org1 (200)
    call_endpoint(
        att_client,
        "GET",
        "/api/events/{id}/",
        path=f"/api/events/{ev1_id}/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "GET",
        "/api/events/{id}/",
        path=f"/api/events/{ev1_id}/",
        expected_status=200,
        is_valid=True,
    )

    call_endpoint(
        att_client,
        "PATCH",
        "/api/events/{id}/",
        path=f"/api/events/{ev1_id}/",
        data={"title": "Hijack"},
        expected_status=403,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "PATCH",
        "/api/events/{id}/",
        path=f"/api/events/{ev1_id}/",
        data={"venue": "Updated Main Arena"},
        expected_status=200,
        is_valid=True,
    )

    # Publish fails without ticket types -> add ticket types -> publish succeeds
    call_endpoint(
        org1_client,
        "POST",
        "/api/events/{id}/publish/",
        path=f"/api/events/{ev1_id}/publish/",
        expected_status=400,
        is_valid=False,
    )

    call_endpoint(
        org1_client,
        "POST",
        "/api/events/{id}/ticket-types/",
        path=f"/api/events/{ev1_id}/ticket-types/",
        data={
            "name": "Bad Price",
            "price": "-5.00",
            "total_quantity": 10,
            "sale_start": (now - timedelta(hours=1)).isoformat(),
            "sale_end": (now + timedelta(days=9)).isoformat(),
            "max_per_purchase": 5,
        },
        expected_status=400,
        is_valid=False,
    )
    tt_id = call_endpoint(
        org1_client,
        "POST",
        "/api/events/{id}/ticket-types/",
        path=f"/api/events/{ev1_id}/ticket-types/",
        data={
            "name": "Regular",
            "price": "200.00",
            "total_quantity": 50,
            "sale_start": (now - timedelta(hours=1)).isoformat(),
            "sale_end": (now + timedelta(days=9)).isoformat(),
            "max_per_purchase": 5,
        },
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    tt_temp_id = call_endpoint(
        org1_client,
        "POST",
        "/api/events/{id}/ticket-types/",
        path=f"/api/events/{ev1_id}/ticket-types/",
        data={
            "name": "Temp Tier",
            "price": "100.00",
            "total_quantity": 10,
            "sale_start": (now - timedelta(hours=1)).isoformat(),
            "sale_end": (now + timedelta(days=9)).isoformat(),
            "max_per_purchase": 5,
        },
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    call_endpoint(
        att_client,
        "GET",
        "/api/events/{id}/ticket-types/",
        path=f"/api/events/{ev1_id}/ticket-types/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "GET",
        "/api/events/{id}/ticket-types/",
        path=f"/api/events/{ev1_id}/ticket-types/",
        expected_status=200,
        is_valid=True,
    )

    call_endpoint(
        org1_client,
        "PATCH",
        "/api/events/{id}/ticket-types/{ticket_type_id}/",
        path=f"/api/events/{ev1_id}/ticket-types/{tt_temp_id}/",
        data={"total_quantity": 0},
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "PATCH",
        "/api/events/{id}/ticket-types/{ticket_type_id}/",
        path=f"/api/events/{ev1_id}/ticket-types/{tt_temp_id}/",
        data={"price": "120.00"},
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        org1_client,
        "DELETE",
        "/api/events/{id}/ticket-types/{ticket_type_id}/",
        path=f"/api/events/{ev1_id}/ticket-types/{tt_temp_id}/",
        expected_status=204,
        is_valid=True,
    )
    call_endpoint(
        org1_client,
        "DELETE",
        "/api/events/{id}/ticket-types/{ticket_type_id}/",
        path=f"/api/events/{ev1_id}/ticket-types/{tt_temp_id}/",
        expected_status=404,
        is_valid=False,
    )

    call_endpoint(
        org1_client,
        "POST",
        "/api/events/{id}/publish/",
        path=f"/api/events/{ev1_id}/publish/",
        expected_status=200,
        is_valid=True,
    )

    # Cancel event2 + repeat cancel 409
    call_endpoint(
        org1_client,
        "POST",
        "/api/events/{id}/cancel/",
        path=f"/api/events/{ev2_id}/cancel/",
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        org1_client,
        "POST",
        "/api/events/{id}/cancel/",
        path=f"/api/events/{ev2_id}/cancel/",
        expected_status=409,
        is_valid=False,
    )

    # ------------------------------------------------------------------
    # 5. Bookings, Simulated Payments, Tickets
    # ------------------------------------------------------------------
    call_endpoint(
        att_client,
        "POST",
        "/api/bookings/",
        data={"event_id": ev1_id, "items": [{"ticket_type_id": tt_id, "quantity": 99}]},
        expected_status=400,
        is_valid=False,
    )
    booking_id = call_endpoint(
        att_client,
        "POST",
        "/api/bookings/",
        data={"event_id": ev1_id, "items": [{"ticket_type_id": tt_id, "quantity": 2}]},
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    call_endpoint(api_client, "GET", "/api/bookings/", expected_status=401, is_valid=False)
    call_endpoint(att_client, "GET", "/api/bookings/", expected_status=200, is_valid=True)

    call_endpoint(
        att_client,
        "GET",
        "/api/bookings/{id}/",
        path="/api/bookings/99999/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        att_client,
        "GET",
        "/api/bookings/{id}/",
        path=f"/api/bookings/{booking_id}/",
        expected_status=200,
        is_valid=True,
    )

    call_endpoint(
        att_client,
        "POST",
        "/api/bookings/{id}/payments/",
        path="/api/bookings/99999/payments/",
        expected_status=404,
        is_valid=False,
    )
    payment_id = call_endpoint(
        att_client,
        "POST",
        "/api/bookings/{id}/payments/",
        path=f"/api/bookings/{booking_id}/payments/",
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    call_endpoint(
        att_client,
        "POST",
        "/api/payments/{id}/simulate/",
        path=f"/api/payments/{payment_id}/simulate/",
        data={"result": "invalid"},
        expected_status=400,
        is_valid=False,
    )
    sim_res = call_endpoint(
        att_client,
        "POST",
        "/api/payments/{id}/simulate/",
        path=f"/api/payments/{payment_id}/simulate/",
        data={"result": "success"},
        expected_status=200,
        is_valid=True,
    ).json()
    ticket = sim_res["booking"]["tickets"][0]
    ticket_id = ticket["id"]

    call_endpoint(api_client, "GET", "/api/tickets/", expected_status=401, is_valid=False)
    call_endpoint(att_client, "GET", "/api/tickets/", expected_status=200, is_valid=True)

    call_endpoint(
        att_client,
        "GET",
        "/api/tickets/{id}/",
        path="/api/tickets/99999/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        att_client,
        "GET",
        "/api/tickets/{id}/",
        path=f"/api/tickets/{ticket_id}/",
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        att_client,
        "GET",
        "/api/tickets/{id}/qr/",
        path="/api/tickets/99999/qr/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        att_client,
        "GET",
        "/api/tickets/{id}/qr/",
        path=f"/api/tickets/{ticket_id}/qr/",
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        att_client,
        "GET",
        "/api/tickets/{id}/download/",
        path="/api/tickets/99999/download/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        att_client,
        "GET",
        "/api/tickets/{id}/download/",
        path=f"/api/tickets/{ticket_id}/download/",
        expected_status=200,
        is_valid=True,
    )

    # ------------------------------------------------------------------
    # 6. Staff, POS, Scanner, Attendance
    # ------------------------------------------------------------------
    call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/pos-accounts/",
        data={"email": "badpos@tickethub.test", "password": "123", "full_name": "Bad"},
        expected_status=400,
        is_valid=False,
    )
    pos_id = call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/pos-accounts/",
        data={"email": "e2e.pos@tickethub.test", "password": TEST_PASSWORD, "full_name": "E2E POS"},
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    call_endpoint(att_client, "GET", "/api/organizer/pos-accounts/", expected_status=403, is_valid=False)
    call_endpoint(org1_client, "GET", "/api/organizer/pos-accounts/", expected_status=200, is_valid=True)

    call_endpoint(
        org1_client,
        "GET",
        "/api/organizer/pos-accounts/{id}/",
        path="/api/organizer/pos-accounts/99999/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "GET",
        "/api/organizer/pos-accounts/{id}/",
        path=f"/api/organizer/pos-accounts/{pos_id}/",
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        org1_client,
        "PATCH",
        "/api/organizer/pos-accounts/{id}/",
        path=f"/api/organizer/pos-accounts/{pos_id}/",
        data={"password": "123"},
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "PATCH",
        "/api/organizer/pos-accounts/{id}/",
        path=f"/api/organizer/pos-accounts/{pos_id}/",
        data={"full_name": "E2E POS Updated"},
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        org1_client,
        "PUT",
        "/api/organizer/pos-accounts/{id}/events/",
        path=f"/api/organizer/pos-accounts/{pos_id}/events/",
        data={"event_ids": [99999]},
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "PUT",
        "/api/organizer/pos-accounts/{id}/events/",
        path=f"/api/organizer/pos-accounts/{pos_id}/events/",
        data={"event_ids": [ev1_id]},
        expected_status=200,
        is_valid=True,
    )

    call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/scanner-accounts/",
        data={"email": "badscan@tickethub.test", "password": "123", "full_name": "Bad"},
        expected_status=400,
        is_valid=False,
    )
    scan_id = call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/scanner-accounts/",
        data={
            "email": "e2e.scanner@tickethub.test",
            "password": TEST_PASSWORD,
            "full_name": "E2E Scanner",
        },
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    call_endpoint(att_client, "GET", "/api/organizer/scanner-accounts/", expected_status=403, is_valid=False)
    call_endpoint(org1_client, "GET", "/api/organizer/scanner-accounts/", expected_status=200, is_valid=True)

    call_endpoint(
        org1_client,
        "GET",
        "/api/organizer/scanner-accounts/{id}/",
        path="/api/organizer/scanner-accounts/99999/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "GET",
        "/api/organizer/scanner-accounts/{id}/",
        path=f"/api/organizer/scanner-accounts/{scan_id}/",
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        org1_client,
        "PATCH",
        "/api/organizer/scanner-accounts/{id}/",
        path=f"/api/organizer/scanner-accounts/{scan_id}/",
        data={"password": "123"},
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "PATCH",
        "/api/organizer/scanner-accounts/{id}/",
        path=f"/api/organizer/scanner-accounts/{scan_id}/",
        data={"full_name": "E2E Scanner Updated"},
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        org1_client,
        "PUT",
        "/api/organizer/scanner-accounts/{id}/events/",
        path=f"/api/organizer/scanner-accounts/{scan_id}/events/",
        data={"event_ids": [99999]},
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "PUT",
        "/api/organizer/scanner-accounts/{id}/events/",
        path=f"/api/organizer/scanner-accounts/{scan_id}/events/",
        data={"event_ids": [ev1_id]},
        expected_status=200,
        is_valid=True,
    )

    call_endpoint(
        org1_client,
        "GET",
        "/api/organizer/events/{id}/stats/",
        path="/api/organizer/events/99999/stats/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "GET",
        "/api/organizer/events/{id}/stats/",
        path=f"/api/organizer/events/{ev1_id}/stats/",
        expected_status=200,
        is_valid=True,
    )

    pos_user = User.objects.get(email="e2e.pos@tickethub.test")
    pos_client = make_auth_client(pos_user)
    scan_user = User.objects.get(email="e2e.scanner@tickethub.test")
    scan_client = make_auth_client(scan_user)

    call_endpoint(att_client, "GET", "/api/pos/events/", expected_status=403, is_valid=False)
    call_endpoint(pos_client, "GET", "/api/pos/events/", expected_status=200, is_valid=True)

    call_endpoint(
        pos_client,
        "POST",
        "/api/pos/sales/",
        data={"event_id": ev2_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        expected_status=403,
        is_valid=False,
    )
    call_endpoint(
        pos_client,
        "POST",
        "/api/pos/sales/",
        data={"event_id": ev1_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        expected_status=201,
        is_valid=True,
    )
    call_endpoint(att_client, "GET", "/api/pos/sales/", expected_status=403, is_valid=False)
    call_endpoint(pos_client, "GET", "/api/pos/sales/", expected_status=200, is_valid=True)

    call_endpoint(att_client, "GET", "/api/scanner/events/", expected_status=403, is_valid=False)
    call_endpoint(scan_client, "GET", "/api/scanner/events/", expected_status=200, is_valid=True)

    call_endpoint(
        scan_client,
        "POST",
        "/api/tickets/validate/",
        data={"ticket_identifier": "NON-EXISTENT-QR"},
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        scan_client,
        "POST",
        "/api/tickets/validate/",
        data={"ticket_identifier": ticket["qr_token"], "event_id": ev1_id},
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        scan_client,
        "GET",
        "/api/scanner/events/{id}/attendance/",
        path=f"/api/scanner/events/{ev2_id}/attendance/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        scan_client,
        "GET",
        "/api/scanner/events/{id}/attendance/",
        path=f"/api/scanner/events/{ev1_id}/attendance/",
        expected_status=200,
        is_valid=True,
    )

    # ------------------------------------------------------------------
    # 7. Finance, Payouts & Dashboards
    # ------------------------------------------------------------------
    call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/payout-accounts/",
        data={
            "account_type": "INVALID_TYPE",
            "bank_name": "Bank",
            "account_name": "Org",
            "account_number": "1234",
        },
        expected_status=400,
        is_valid=False,
    )
    pa_keep_id = call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/payout-accounts/",
        data={
            "account_type": "BANK",
            "bank_name": "CBE",
            "account_name": "E2E Events 1",
            "account_number": "100011223344",
        },
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    pa_del_id = call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/payout-accounts/",
        data={
            "account_type": "MOBILE_MONEY",
            "bank_name": "Telebirr",
            "account_name": "E2E Events 1",
            "account_number": "0911123456",
        },
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    call_endpoint(att_client, "GET", "/api/organizer/payout-accounts/", expected_status=403, is_valid=False)
    call_endpoint(org1_client, "GET", "/api/organizer/payout-accounts/", expected_status=200, is_valid=True)

    call_endpoint(
        org1_client,
        "GET",
        "/api/organizer/payout-accounts/{id}/",
        path="/api/organizer/payout-accounts/99999/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "GET",
        "/api/organizer/payout-accounts/{id}/",
        path=f"/api/organizer/payout-accounts/{pa_keep_id}/",
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        org1_client,
        "PATCH",
        "/api/organizer/payout-accounts/{id}/",
        path=f"/api/organizer/payout-accounts/{pa_keep_id}/",
        data={"account_type": "BAD"},
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(
        org1_client,
        "PATCH",
        "/api/organizer/payout-accounts/{id}/",
        path=f"/api/organizer/payout-accounts/{pa_keep_id}/",
        data={"bank_name": "CBE Main"},
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        org1_client,
        "DELETE",
        "/api/organizer/payout-accounts/{id}/",
        path=f"/api/organizer/payout-accounts/{pa_del_id}/",
        expected_status=204,
        is_valid=True,
    )

    call_endpoint(pos_client, "GET", "/api/organizer/balance/", expected_status=403, is_valid=False)
    call_endpoint(org1_client, "GET", "/api/organizer/balance/", expected_status=200, is_valid=True)

    call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/payouts/",
        data={"payout_account_id": pa_keep_id, "amount": "999999.00"},
        expected_status=400,
        is_valid=False,
    )
    payout1_id = call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/payouts/",
        data={"payout_account_id": pa_keep_id, "amount": "100.00"},
        expected_status=201,
        is_valid=True,
    ).json()["id"]
    payout2_id = call_endpoint(
        org1_client,
        "POST",
        "/api/organizer/payouts/",
        data={"payout_account_id": pa_keep_id, "amount": "50.00"},
        expected_status=201,
        is_valid=True,
    ).json()["id"]

    # Deleting pa_keep_id now fails with 409 because it has payout requests
    call_endpoint(
        org1_client,
        "DELETE",
        "/api/organizer/payout-accounts/{id}/",
        path=f"/api/organizer/payout-accounts/{pa_keep_id}/",
        expected_status=409,
        is_valid=False,
    )

    call_endpoint(att_client, "GET", "/api/organizer/payouts/", expected_status=403, is_valid=False)
    call_endpoint(org1_client, "GET", "/api/organizer/payouts/", expected_status=200, is_valid=True)

    call_endpoint(att_client, "GET", "/api/organizer/transactions/", expected_status=403, is_valid=False)
    call_endpoint(org1_client, "GET", "/api/organizer/transactions/", expected_status=200, is_valid=True)

    call_endpoint(org1_client, "GET", "/api/admin/payouts/", expected_status=403, is_valid=False)
    call_endpoint(admin_client, "GET", "/api/admin/payouts/", expected_status=200, is_valid=True)

    call_endpoint(
        org1_client,
        "POST",
        "/api/admin/payouts/{id}/approve/",
        path=f"/api/admin/payouts/{payout1_id}/approve/",
        data={"admin_notes": "Self-approve forbidden"},
        expected_status=403,
        is_valid=False,
    )
    call_endpoint(
        admin_client,
        "POST",
        "/api/admin/payouts/{id}/approve/",
        path=f"/api/admin/payouts/{payout1_id}/approve/",
        data={"admin_notes": "Approved E2E"},
        expected_status=200,
        is_valid=True,
    )
    call_endpoint(
        admin_client,
        "POST",
        "/api/admin/payouts/{id}/reject/",
        path=f"/api/admin/payouts/{payout1_id}/reject/",
        data={"admin_notes": "Already approved"},
        expected_status=409,
        is_valid=False,
    )
    call_endpoint(
        admin_client,
        "POST",
        "/api/admin/payouts/{id}/reject/",
        path=f"/api/admin/payouts/{payout2_id}/reject/",
        data={"admin_notes": "Rejected E2E"},
        expected_status=200,
        is_valid=True,
    )

    call_endpoint(org1_client, "GET", "/api/admin/transactions/", expected_status=403, is_valid=False)
    call_endpoint(admin_client, "GET", "/api/admin/transactions/", expected_status=200, is_valid=True)

    call_endpoint(
        admin_client,
        "GET",
        "/api/admin/organizers/{id}/balance/",
        path="/api/admin/organizers/99999/balance/",
        expected_status=404,
        is_valid=False,
    )
    call_endpoint(
        admin_client,
        "GET",
        "/api/admin/organizers/{id}/balance/",
        path=f"/api/admin/organizers/{org1_profile_id}/balance/",
        expected_status=200,
        is_valid=True,
    )

    call_endpoint(org1_client, "GET", "/api/admin/platform-settings/", expected_status=403, is_valid=False)
    call_endpoint(admin_client, "GET", "/api/admin/platform-settings/", expected_status=200, is_valid=True)

    call_endpoint(
        admin_client,
        "PATCH",
        "/api/admin/platform-settings/",
        data={"fee_percent": "150.00"},
        expected_status=400,
        is_valid=False,
    )
    call_endpoint(
        admin_client,
        "PATCH",
        "/api/admin/platform-settings/",
        data={"fee_percent": "7.50"},
        expected_status=200,
        is_valid=True,
    )

    # Dashboard (rejected organizer -> 403; valid for all 5 active roles -> 200)
    call_endpoint(org2_client, "GET", "/api/dashboard/", expected_status=403, is_valid=False)
    for role_client in (admin_client, org1_client, pos_client, scan_client, att_client):
        call_endpoint(role_client, "GET", "/api/dashboard/", expected_status=200, is_valid=True)

    # ------------------------------------------------------------------
    # 8. Assert 100% OpenAPI Endpoint Coverage
    # ------------------------------------------------------------------
    http_methods = {"get", "post", "put", "patch", "delete"}
    all_schema_ops = {
        (method, path)
        for path, ops in schema_paths.items()
        for method in ops
        if method in http_methods
    }

    missing_valid = sorted(all_schema_ops - covered_valid)
    assert not missing_valid, f"Endpoints not tested with valid data: {missing_valid}"

    # Health, schema, and docs are open GET-only endpoints (405 on POST is already verified)
    open_get_only = {("get", "/api/health/"), ("get", "/api/schema/"), ("get", "/api/docs/")}
    missing_invalid = sorted((all_schema_ops - open_get_only) - covered_invalid)
    assert not missing_invalid, f"Endpoints not tested with invalid/unauth data: {missing_invalid}"
