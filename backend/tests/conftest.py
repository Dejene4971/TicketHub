"""Shared pytest fixtures for TicketHub backend tests."""

from collections.abc import Callable

from django.core.cache import cache
import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import OrganizerProfile, User

TEST_PASSWORD = "StrongTestPassword!123"


@pytest.fixture(autouse=True)
def clear_django_cache() -> None:
    """Reset cache (including DRF throttle buckets) before every test."""
    cache.clear()


@pytest.fixture
def api_client() -> APIClient:
    """Return an unauthenticated DRF APIClient."""
    return APIClient()


@pytest.fixture
def make_auth_client() -> Callable[[User], APIClient]:
    """Factory returning an APIClient authenticated as the given user via JWT."""

    def _factory(user: User) -> APIClient:
        client = APIClient()
        refresh = RefreshToken.for_user(user)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        return client

    return _factory


@pytest.fixture
def admin_user(db: None) -> User:
    return User.objects.create_superuser(
        email="admin@tickethub.test",
        password=TEST_PASSWORD,
        full_name="Platform Admin",
    )


@pytest.fixture
def attendee_user(db: None) -> User:
    return User.objects.create_user(
        email="attendee@tickethub.test",
        password=TEST_PASSWORD,
        full_name="Test Attendee",
        role=User.Role.ATTENDEE,
    )


@pytest.fixture
def second_attendee_user(db: None) -> User:
    return User.objects.create_user(
        email="attendee.second@tickethub.test",
        password=TEST_PASSWORD,
        full_name="Second Attendee",
        role=User.Role.ATTENDEE,
    )


@pytest.fixture
def approved_organizer(db: None) -> User:
    user = User.objects.create_user(
        email="organizer.approved@tickethub.test",
        password=TEST_PASSWORD,
        full_name="Approved Organizer",
        role=User.Role.ORGANIZER,
    )
    OrganizerProfile.objects.create(
        user=user,
        organization_name="Approved Events Co.",
        status=OrganizerProfile.Status.APPROVED,
    )
    return user


@pytest.fixture
def second_approved_organizer(db: None) -> User:
    user = User.objects.create_user(
        email="organizer.second@tickethub.test",
        password=TEST_PASSWORD,
        full_name="Second Approved Organizer",
        role=User.Role.ORGANIZER,
    )
    OrganizerProfile.objects.create(
        user=user,
        organization_name="Second Events Co.",
        status=OrganizerProfile.Status.APPROVED,
    )
    return user


@pytest.fixture
def pending_organizer(db: None) -> User:
    user = User.objects.create_user(
        email="organizer.pending@tickethub.test",
        password=TEST_PASSWORD,
        full_name="Pending Organizer",
        role=User.Role.ORGANIZER,
    )
    OrganizerProfile.objects.create(
        user=user,
        organization_name="Pending Events Co.",
        status=OrganizerProfile.Status.PENDING,
    )
    return user


@pytest.fixture
def rejected_organizer(db: None) -> User:
    user = User.objects.create_user(
        email="organizer.rejected@tickethub.test",
        password=TEST_PASSWORD,
        full_name="Rejected Organizer",
        role=User.Role.ORGANIZER,
    )
    OrganizerProfile.objects.create(
        user=user,
        organization_name="Rejected Events Co.",
        status=OrganizerProfile.Status.REJECTED,
        rejection_note="Incomplete verification details.",
    )
    return user


@pytest.fixture
def pos_user(db: None) -> User:
    return User.objects.create_user(
        email="pos@tickethub.test",
        password=TEST_PASSWORD,
        full_name="POS Staff",
        role=User.Role.POS,
    )


@pytest.fixture
def scanner_user(db: None) -> User:
    return User.objects.create_user(
        email="scanner@tickethub.test",
        password=TEST_PASSWORD,
        full_name="Scanner Staff",
        role=User.Role.SCANNER,
    )
