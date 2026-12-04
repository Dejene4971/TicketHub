"""Role-based and object-level permission classes and queryset scoping mixins."""

from typing import Any

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import QuerySet
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView


class HasRole(BasePermission):
    """Base permission checking whether the authenticated user has an allowed role."""

    allowed_roles: tuple[str, ...] = ()
    code = "FORBIDDEN"
    message = "You do not have permission to perform this action."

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

    Returns 403 with code ORGANIZER_NOT_APPROVED if the user has role ORGANIZER
    but their profile is PENDING or REJECTED.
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
        try:
            profile = user.organizer_profile
        except ObjectDoesNotExist:
            profile = None
        if profile is None or getattr(profile, "status", None) != "APPROVED":
            self.code = "ORGANIZER_NOT_APPROVED"
            self.message = "Your organizer account is pending approval or was rejected."
            return False
        return True


class IsAdminOrApprovedOrganizer(BasePermission):
    """Allows access to ADMIN users or APPROVED ORGANIZER users."""

    code = "FORBIDDEN"
    message = "Admin or approved organizer access required."

    def has_permission(self, request: Request, view: APIView) -> bool:
        if IsAdmin().has_permission(request, view):
            return True
        organizer_perm = IsApprovedOrganizer()
        if organizer_perm.has_permission(request, view):
            return True
        if getattr(request.user, "role", None) == "ORGANIZER":
            self.code = organizer_perm.code
            self.message = organizer_perm.message
        return False


class RolesOrApprovedOrganizerPermission(BasePermission):
    """
    Reusable permission allowing specific roles plus APPROVED ORGANIZERs.

    Unapproved organizers receive 403 ORGANIZER_NOT_APPROVED.
    """

    allowed_roles: tuple[str, ...] = ()
    code = "FORBIDDEN"
    message = "You do not have permission to perform this action."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if getattr(user, "role", None) in self.allowed_roles:
            return True
        if getattr(user, "role", None) == "ORGANIZER":
            org_perm = IsApprovedOrganizer()
            if org_perm.has_permission(request, view):
                return True
            self.code = org_perm.code
            self.message = org_perm.message
            return False
        return False


class IsObjectOwnerOrAdmin(BasePermission):
    """
    Reusable object-level permission verifying ownership or ADMIN role.

    Views can set `owner_lookup = "user"` (or `"organizer"`, `"attendee"`, etc.).
    Supports nested dot paths such as `"organizer.user"`.
    """

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if getattr(user, "role", None) == "ADMIN":
            return True

        owner_lookup = getattr(view, "owner_lookup", "user")
        current = obj
        for part in owner_lookup.split("."):
            current = getattr(current, part, None)
            if current is None:
                return False
        return current == user


class ScopedQuerysetMixin:
    """
    Mixin for DRF generic views / viewsets that enforces queryset scoping.

    Subclasses implement `scope_queryset(self, queryset, user)` so records outside
    a user's ownership or role scope are excluded from the queryset (yielding 404
    on detail retrieval rather than leaking existence).
    """

    def scope_queryset(self, queryset: QuerySet[Any], user: Any) -> QuerySet[Any]:
        return queryset

    def get_queryset(self) -> QuerySet[Any]:
        base_qs = super().get_queryset()  # type: ignore[misc]
        return self.scope_queryset(base_qs, self.request.user)  # type: ignore[attr-defined]
