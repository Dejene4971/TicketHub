"""Phase 6 tests for OpenAPI schema coverage, throttling, error envelope, N+1 queries, and seeding."""

from collections.abc import Callable
from io import StringIO

import pytest
from django.core.management import call_command
from django.db import connection
from django.db.models import Sum
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient, APIRequestFactory

from apps.accounts.models import User
from apps.bookings.models import Payment
from apps.common.exceptions import custom_exception_handler
from apps.events.models import Event
from apps.finance.models import FinancialTransaction, PayoutRequest
from apps.staff.models import POSAccount, ScannerAccount
from apps.tickets.models import CheckIn, Ticket


REQUIRED_PDF_ENDPOINTS: list[tuple[str, str]] = [
    ("post", "/api/auth/register/"),
    ("post", "/api/auth/login/"),
    ("get", "/api/auth/me/"),
    ("get", "/api/events/"),
    ("post", "/api/events/"),
    ("get", "/api/events/{id}/"),
    ("patch", "/api/events/{id}/"),
    ("post", "/api/events/{id}/publish/"),
    ("post", "/api/events/{id}/cancel/"),
    ("get", "/api/events/{id}/ticket-types/"),
    ("post", "/api/bookings/"),
    ("get", "/api/bookings/"),
    ("get", "/api/bookings/{id}/"),
    ("post", "/api/bookings/{id}/payments/"),
    ("post", "/api/payments/{id}/simulate/"),
    ("post", "/api/pos/sales/"),
    ("get", "/api/pos/sales/"),
    ("get", "/api/tickets/"),
    ("post", "/api/tickets/validate/"),
    ("get", "/api/organizer/balance/"),
    ("get", "/api/organizer/payouts/"),
    ("post", "/api/organizer/payouts/"),
    ("get", "/api/admin/payouts/"),
    ("post", "/api/admin/payouts/{id}/approve/"),
    ("post", "/api/admin/payouts/{id}/reject/"),
    ("get", "/api/dashboard/"),
]


@pytest.mark.django_db
class TestPhase6OpenAPIAndErrors:
    def test_openapi_schema_includes_all_26_required_endpoints(
        self, api_client: APIClient
    ) -> None:
        res = api_client.get("/api/schema/?format=json")
        assert res.status_code == 200
        schema = res.json()
        paths = schema["paths"]

        for method, path in REQUIRED_PDF_ENDPOINTS:
            assert path in paths, f"Missing OpenAPI path: {path}"
            assert method in paths[path], f"Missing HTTP method {method} on {path}"

    def test_unhandled_exception_returns_consistent_500_envelope(self) -> None:
        factory = APIRequestFactory()
        request = factory.get("/api/boom/")
        response = custom_exception_handler(
            RuntimeError("sensitive db detail"), {"request": request}
        )
        assert response.status_code == 500
        body = response.data
        assert body["error"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "sensitive db detail" not in body["error"]["message"]

    def test_login_and_registration_throttling(self, api_client: APIClient) -> None:
        # Registration throttle default is 5/minute
        for idx in range(5):
            res = api_client.post(
                "/api/auth/register/",
                {
                    "email": f"throttle{idx}@example.com",
                    "password": "StrongTestPassword!123",
                    "full_name": "Throttle User",
                },
                format="json",
            )
            assert res.status_code == 201

        throttled_reg = api_client.post(
            "/api/auth/register/",
            {
                "email": "throttle5@example.com",
                "password": "StrongTestPassword!123",
                "full_name": "Throttle User",
            },
            format="json",
        )
        assert throttled_reg.status_code == 429
        assert throttled_reg.json()["error"]["code"] == "THROTTLED"

        # Login throttle default is 10/minute
        for _ in range(10):
            res = api_client.post(
                "/api/auth/login/",
                {"email": "nonexistent@example.com", "password": "wrong"},
                format="json",
            )
            assert res.status_code == 401

        throttled_login = api_client.post(
            "/api/auth/login/",
            {"email": "nonexistent@example.com", "password": "wrong"},
            format="json",
        )
        assert throttled_login.status_code == 429
        assert throttled_login.json()["error"]["code"] == "THROTTLED"


@pytest.mark.django_db
class TestSeedDemoDataAndQueryPerformance:
    def test_seed_demo_data_is_idempotent_and_financially_consistent(self) -> None:
        out = StringIO()
        call_command("seed_demo_data", stdout=out)
        assert "Demo data seeded successfully" in out.getvalue()
        assert "admin@tickethub.test" in out.getvalue()

        # Second invocation skips cleanly without duplicating data
        out2 = StringIO()
        call_command("seed_demo_data", stdout=out2)
        assert "skipping creation" in out2.getvalue()

        assert User.objects.filter(role=User.Role.ADMIN).count() == 1
        assert User.objects.filter(role=User.Role.ORGANIZER).count() == 3
        assert User.objects.filter(role=User.Role.ATTENDEE).count() == 3
        assert POSAccount.objects.count() == 2
        assert ScannerAccount.objects.count() == 2
        assert Event.objects.count() == 5
        assert Ticket.objects.count() >= 10
        assert CheckIn.objects.count() == 3
        assert PayoutRequest.objects.filter(status=PayoutRequest.Status.APPROVED).count() == 1
        assert PayoutRequest.objects.filter(status=PayoutRequest.Status.REJECTED).count() == 1
        assert PayoutRequest.objects.filter(status=PayoutRequest.Status.PENDING).count() == 2

        total_sales = FinancialTransaction.objects.filter(
            type=FinancialTransaction.TransactionType.SALE
        ).aggregate(s=Sum("amount"))["s"]
        total_success_payments = Payment.objects.filter(
            status=Payment.Status.SUCCESS
        ).aggregate(s=Sum("amount"))["s"]
        assert total_sales == total_success_payments

    def test_list_endpoints_bounded_query_counts(
        self, make_auth_client: Callable[[User], APIClient]
    ) -> None:
        call_command("seed_demo_data", stdout=StringIO())

        admin = User.objects.get(email="admin@tickethub.test")
        org1 = User.objects.get(email="organizer1@tickethub.test")
        att1 = User.objects.get(email="attendee1@tickethub.test")

        admin_client = make_auth_client(admin)
        org_client = make_auth_client(org1)
        att_client = make_auth_client(att1)

        endpoints_and_max = [
            (att_client, "/api/events/", 6),
            (org_client, "/api/bookings/", 10),
            (org_client, "/api/tickets/", 6),
            (org_client, "/api/organizer/payouts/", 6),
            (org_client, "/api/organizer/transactions/", 6),
            (admin_client, "/api/admin/payouts/", 6),
        ]

        for client, url, max_queries in endpoints_and_max:
            with CaptureQueriesContext(connection) as ctx:
                res = client.get(url)
            assert res.status_code == 200, url
            assert len(ctx) <= max_queries, f"{url} executed {len(ctx)} queries (max {max_queries})"
