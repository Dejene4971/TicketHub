"""Phase 1 tests for accounts, JWT authentication, organizer approval, and RBAC."""

from collections.abc import Callable

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import OrganizerProfile, User
from tests.conftest import TEST_PASSWORD


@pytest.mark.django_db
class TestAttendeeRegistration:
    def test_register_attendee_success_and_ignores_role_injection(
        self, api_client: APIClient
    ) -> None:
        payload = {
            "email": "NewUser@Example.com",
            "password": TEST_PASSWORD,
            "full_name": "Jane Doe",
            "phone": "+251911000111",
            "role": "ADMIN",  # Must be ignored
        }
        response = api_client.post("/api/auth/register/", payload, format="json")
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newuser@example.com"
        assert data["role"] == User.Role.ATTENDEE

        user = User.objects.get(email="newuser@example.com")
        assert user.role == User.Role.ATTENDEE
        assert user.check_password(TEST_PASSWORD)
        assert user.password != TEST_PASSWORD

    def test_register_duplicate_email_fails(
        self, api_client: APIClient, attendee_user: User
    ) -> None:
        payload = {
            "email": attendee_user.email.upper(),
            "password": TEST_PASSWORD,
            "full_name": "Duplicate User",
        }
        response = api_client.post("/api/auth/register/", payload, format="json")
        assert response.status_code == 400
        body = response.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert "email" in body["error"]["details"]

    def test_register_weak_password_fails(self, api_client: APIClient) -> None:
        payload = {
            "email": "weakpass@example.com",
            "password": "123",
            "full_name": "Weak Pass",
        }
        response = api_client.post("/api/auth/register/", payload, format="json")
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.django_db
class TestLoginLogoutAndMe:
    def test_login_success_and_protected_me(
        self, api_client: APIClient, attendee_user: User
    ) -> None:
        response = api_client.post(
            "/api/auth/login/",
            {"email": attendee_user.email, "password": TEST_PASSWORD},
            format="json",
        )
        assert response.status_code == 200
        data = response.json()
        assert "access" in data
        assert "refresh" in data
        assert data["user"]["role"] == User.Role.ATTENDEE
        assert data["user"]["organizer_status"] is None

        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {data['access']}")
        me_response = api_client.get("/api/auth/me/")
        assert me_response.status_code == 200
        assert me_response.json()["email"] == attendee_user.email

    def test_login_wrong_password_returns_401(
        self, api_client: APIClient, attendee_user: User
    ) -> None:
        response = api_client.post(
            "/api/auth/login/",
            {"email": attendee_user.email, "password": "WrongPassword!99"},
            format="json",
        )
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "AUTHENTICATION_FAILED"

    def test_inactive_user_cannot_login(
        self, api_client: APIClient, attendee_user: User
    ) -> None:
        attendee_user.is_active = False
        attendee_user.save(update_fields=["is_active"])

        response = api_client.post(
            "/api/auth/login/",
            {"email": attendee_user.email, "password": TEST_PASSWORD},
            format="json",
        )
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "AUTHENTICATION_FAILED"

    def test_jwt_required_on_protected_endpoints(self, api_client: APIClient) -> None:
        response = api_client.get("/api/auth/me/")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"

    def test_logout_blacklists_refresh_token(
        self, api_client: APIClient, attendee_user: User
    ) -> None:
        login_res = api_client.post(
            "/api/auth/login/",
            {"email": attendee_user.email, "password": TEST_PASSWORD},
            format="json",
        )
        access = login_res.json()["access"]
        refresh = login_res.json()["refresh"]

        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        logout_res = api_client.post(
            "/api/auth/logout/",
            {"refresh": refresh},
            format="json",
        )
        assert logout_res.status_code == 204

        # Refreshing with blacklisted token must fail
        api_client.credentials()
        refresh_res = api_client.post(
            "/api/auth/token/refresh/",
            {"refresh": refresh},
            format="json",
        )
        assert refresh_res.status_code == 401

    def test_update_me_and_change_password(
        self,
        api_client: APIClient,
        make_auth_client: Callable[[User], APIClient],
        attendee_user: User,
    ) -> None:
        client = make_auth_client(attendee_user)
        patch_res = client.patch(
            "/api/auth/me/",
            {"full_name": "Updated Name", "role": "ADMIN"},
            format="json",
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["full_name"] == "Updated Name"
        assert patch_res.json()["role"] == User.Role.ATTENDEE

        new_password = "NewEvenStrongerPassword!456"
        bad_pw_res = client.post(
            "/api/auth/change-password/",
            {"current_password": "WrongPassword", "new_password": new_password},
            format="json",
        )
        assert bad_pw_res.status_code == 400

        ok_pw_res = client.post(
            "/api/auth/change-password/",
            {"current_password": TEST_PASSWORD, "new_password": new_password},
            format="json",
        )
        assert ok_pw_res.status_code == 204

        login_res = api_client.post(
            "/api/auth/login/",
            {"email": attendee_user.email, "password": new_password},
            format="json",
        )
        assert login_res.status_code == 200


@pytest.mark.django_db
class TestOrganizerRegistrationAndApproval:
    def test_organizer_register_creates_pending_profile(
        self, api_client: APIClient
    ) -> None:
        response = api_client.post(
            "/api/auth/organizer/register/",
            {
                "email": "org@example.com",
                "password": TEST_PASSWORD,
                "full_name": "Org Owner",
                "phone": "+251911223344",
                "organization_name": "Addis Live",
                "description": "Concerts and festivals",
            },
            format="json",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["role"] == User.Role.ORGANIZER
        assert data["organizer_status"] == OrganizerProfile.Status.PENDING

    def test_unapproved_organizer_can_login_but_blocked_from_organizer_endpoints(
        self,
        api_client: APIClient,
        make_auth_client: Callable[[User], APIClient],
        pending_organizer: User,
        rejected_organizer: User,
        approved_organizer: User,
    ) -> None:
        # Pending organizer can log in and see status
        login_res = api_client.post(
            "/api/auth/login/",
            {"email": pending_organizer.email, "password": TEST_PASSWORD},
            format="json",
        )
        assert login_res.status_code == 200
        assert login_res.json()["user"]["organizer_status"] == OrganizerProfile.Status.PENDING

        # Pending and rejected organizers receive 403 ORGANIZER_NOT_APPROVED
        for org_user in (pending_organizer, rejected_organizer):
            client = make_auth_client(org_user)
            res = client.get("/api/organizer/profile/")
            assert res.status_code == 403
            assert res.json()["error"]["code"] == "ORGANIZER_NOT_APPROVED"

        # Approved organizer succeeds
        approved_client = make_auth_client(approved_organizer)
        ok_res = approved_client.get("/api/organizer/profile/")
        assert ok_res.status_code == 200
        assert ok_res.json()["status"] == OrganizerProfile.Status.APPROVED

        patch_res = approved_client.patch(
            "/api/organizer/profile/",
            {"organization_name": "Updated Co.", "status": "REJECTED"},
            format="json",
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["organization_name"] == "Updated Co."
        assert patch_res.json()["status"] == OrganizerProfile.Status.APPROVED

    def test_admin_approve_and_reject_organizer(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        pending_organizer: User,
        attendee_user: User,
    ) -> None:
        profile = pending_organizer.organizer_profile

        # Non-admin blocked
        attendee_client = make_auth_client(attendee_user)
        forbidden = attendee_client.post(f"/api/admin/organizers/{profile.id}/approve/")
        assert forbidden.status_code == 403

        admin_client = make_auth_client(admin_user)
        approve_res = admin_client.post(f"/api/admin/organizers/{profile.id}/approve/")
        assert approve_res.status_code == 200
        assert approve_res.json()["status"] == OrganizerProfile.Status.APPROVED

        # Approved organizer can now access organizer endpoint
        org_client = make_auth_client(pending_organizer)
        assert org_client.get("/api/organizer/profile/").status_code == 200

        # Duplicate approve returns 409
        dup_res = admin_client.post(f"/api/admin/organizers/{profile.id}/approve/")
        assert dup_res.status_code == 409

        # Create another pending organizer and reject
        other_org = User.objects.create_user(
            email="other.org@example.com",
            password=TEST_PASSWORD,
            full_name="Other Org",
            role=User.Role.ORGANIZER,
        )
        other_profile = OrganizerProfile.objects.create(
            user=other_org,
            organization_name="Other Events",
            status=OrganizerProfile.Status.PENDING,
        )
        reject_res = admin_client.post(
            f"/api/admin/organizers/{other_profile.id}/reject/",
            {"note": "Missing registration documents"},
            format="json",
        )
        assert reject_res.status_code == 200
        assert reject_res.json()["status"] == OrganizerProfile.Status.REJECTED
        assert reject_res.json()["rejection_note"] == "Missing registration documents"

    def test_createsuperuser_assigns_admin_role(self, db: None) -> None:
        superuser = User.objects.create_superuser(
            email="super@tickethub.test",
            password=TEST_PASSWORD,
            full_name="Super User",
        )
        assert superuser.role == User.Role.ADMIN
        assert superuser.is_staff is True
        assert superuser.is_superuser is True


@pytest.mark.django_db
class TestAdminUsersAndRoleMatrix:
    def test_admin_can_list_and_deactivate_users(
        self,
        make_auth_client: Callable[[User], APIClient],
        admin_user: User,
        attendee_user: User,
    ) -> None:
        admin_client = make_auth_client(admin_user)

        list_res = admin_client.get(f"/api/admin/users/?role={User.Role.ATTENDEE}")
        assert list_res.status_code == 200
        assert list_res.json()["count"] == 1

        patch_res = admin_client.patch(
            f"/api/admin/users/{attendee_user.id}/",
            {"is_active": False},
            format="json",
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["is_active"] is False

        # Admin cannot deactivate themselves
        self_res = admin_client.patch(
            f"/api/admin/users/{admin_user.id}/",
            {"is_active": False},
            format="json",
        )
        assert self_res.status_code == 400

    @pytest.mark.parametrize(
        ("user_fixture", "expected_me", "expected_org", "expected_admin"),
        [
            ("admin_user", 200, 403, 200),
            ("approved_organizer", 200, 200, 403),
            ("pending_organizer", 200, 403, 403),
            ("rejected_organizer", 200, 403, 403),
            ("attendee_user", 200, 403, 403),
            ("pos_user", 200, 403, 403),
            ("scanner_user", 200, 403, 403),
        ],
    )
    def test_role_permission_matrix(
        self,
        request: pytest.FixtureRequest,
        make_auth_client: Callable[[User], APIClient],
        user_fixture: str,
        expected_me: int,
        expected_org: int,
        expected_admin: int,
    ) -> None:
        user: User = request.getfixturevalue(user_fixture)
        client = make_auth_client(user)

        assert client.get("/api/auth/me/").status_code == expected_me
        assert client.get("/api/organizer/profile/").status_code == expected_org
        assert client.get("/api/admin/organizers/").status_code == expected_admin
        assert client.get("/api/admin/users/").status_code == expected_admin
