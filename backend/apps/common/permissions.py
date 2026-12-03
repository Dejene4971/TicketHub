"""Base role-based permission classes for TicketHub API."""

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView


class HasRole(BasePermission):
    """Base permission checking whether the authenticated user has an allowed role."""

    allowed_roles: tuple[str, ...] = ()

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) in self.allowed_roles
        )


class IsAdmin(HasRole):
    allowed_roles = ("ADMIN",)


class IsAttendee(HasRole):
    allowed_roles = ("ATTENDEE",)


class IsPOS(HasRole):
    allowed_roles = ("POS",)


class IsScanner(HasRole):
    allowed_roles = ("SCANNER",)


class IsApprovedOrganizer(BasePermission):
    """
    Allows access only to active ORGANIZER users with an APPROVED OrganizerProfile.
    """

    code = "ORGANIZER_NOT_APPROVED"
    message = "Your organizer account is not approved."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if getattr(user, "role", None) != "ORGANIZER":
            self.code = "FORBIDDEN"
            self.message = "Organizer role required."
            return False
        profile = getattr(user, "organizer_profile", None)
        if profile is None or getattr(profile, "status", None) != "APPROVED":
            self.code = "ORGANIZER_NOT_APPROVED"
            self.message = "Your organizer account is pending approval or was rejected."
            return False
        return True
