"""Business logic services for accounts, authentication, and organizer approval."""

from django.contrib.auth.models import update_last_login
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import OrganizerProfile, User
from apps.common.exceptions import (
    ConflictError,
    NotFoundDomainError,
    ValidationDomainError,
)


@transaction.atomic
def register_attendee(
    *,
    email: str,
    password: str,
    full_name: str,
    phone: str = "",
) -> User:
    """Register a new ATTENDEE account. Role is strictly fixed to ATTENDEE."""
    normalized_email = email.strip().lower()
    if User.objects.filter(email__iexact=normalized_email).exists():
        raise ValidationDomainError(
            "Validation failed.",
            details={"email": ["A user with this email already exists."]},
        )
    return User.objects.create_user(
        email=normalized_email,
        password=password,
        full_name=full_name.strip(),
        phone=phone.strip(),
        role=User.Role.ATTENDEE,
    )


@transaction.atomic
def register_organizer(
    *,
    email: str,
    password: str,
    full_name: str,
    organization_name: str,
    phone: str = "",
    description: str = "",
) -> User:
    """Register an ORGANIZER user with a PENDING OrganizerProfile atomically."""
    normalized_email = email.strip().lower()
    if User.objects.filter(email__iexact=normalized_email).exists():
        raise ValidationDomainError(
            "Validation failed.",
            details={"email": ["A user with this email already exists."]},
        )
    user = User.objects.create_user(
        email=normalized_email,
        password=password,
        full_name=full_name.strip(),
        phone=phone.strip(),
        role=User.Role.ORGANIZER,
    )
    OrganizerProfile.objects.create(
        user=user,
        organization_name=organization_name.strip(),
        phone=phone.strip(),
        description=description.strip(),
        status=OrganizerProfile.Status.PENDING,
    )
    return user


def authenticate_user(*, email: str, password: str) -> tuple[User, str, str]:
    """Authenticate an active user by email and issue JWT access + refresh tokens."""
    normalized_email = email.strip().lower()
    user = (
        User.objects.select_related("organizer_profile")
        .filter(email__iexact=normalized_email)
        .first()
    )
    if user is None or not user.check_password(password):
        raise AuthenticationFailed("Invalid email or password.")
    if not user.is_active:
        raise AuthenticationFailed("User account is inactive.")

    update_last_login(None, user)
    refresh = RefreshToken.for_user(user)
    return user, str(refresh.access_token), str(refresh)


def logout_user(*, refresh_token: str, user: User | None = None) -> None:
    """Blacklist the supplied JWT refresh token after verifying token ownership."""
    try:
        token = RefreshToken(refresh_token)
        if user is not None and str(token.get("user_id")) != str(user.pk):
            raise ValidationDomainError(
                "Refresh token does not belong to the authenticated user.",
                code="INVALID_TOKEN",
            )
        token.blacklist()
    except TokenError as exc:
        raise ValidationDomainError(
            "Invalid or expired refresh token.",
            code="INVALID_TOKEN",
        ) from exc


@transaction.atomic
def change_user_password(
    *,
    user: User,
    current_password: str,
    new_password: str,
) -> None:
    """Verify current password and update to the new password."""
    if not user.check_password(current_password):
        raise ValidationDomainError(
            "Validation failed.",
            details={"current_password": ["Current password is incorrect."]},
        )
    user.set_password(new_password)
    user.save(update_fields=["password"])


@transaction.atomic
def approve_organizer(*, profile_id: int, admin_user: User) -> OrganizerProfile:
    """Approve an organizer profile under a row lock."""
    profile = (
        OrganizerProfile.objects.select_for_update()
        .select_related("user")
        .filter(pk=profile_id)
        .first()
    )
    if profile is None:
        raise NotFoundDomainError("Organizer profile not found.")
    if profile.status == OrganizerProfile.Status.APPROVED:
        raise ConflictError(
            "Organizer is already approved.",
            code="ALREADY_APPROVED",
        )

    profile.status = OrganizerProfile.Status.APPROVED
    profile.reviewed_by = admin_user
    profile.reviewed_at = timezone.now()
    profile.rejection_note = ""
    profile.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
            "rejection_note",
            "updated_at",
        ]
    )
    return profile


@transaction.atomic
def reject_organizer(
    *,
    profile_id: int,
    admin_user: User,
    note: str = "",
) -> OrganizerProfile:
    """Reject an organizer profile with an optional note under a row lock."""
    profile = (
        OrganizerProfile.objects.select_for_update()
        .select_related("user")
        .filter(pk=profile_id)
        .first()
    )
    if profile is None:
        raise NotFoundDomainError("Organizer profile not found.")
    if profile.status == OrganizerProfile.Status.REJECTED:
        raise ConflictError(
            "Organizer is already rejected.",
            code="ALREADY_REJECTED",
        )

    profile.status = OrganizerProfile.Status.REJECTED
    profile.reviewed_by = admin_user
    profile.reviewed_at = timezone.now()
    profile.rejection_note = note.strip()
    profile.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
            "rejection_note",
            "updated_at",
        ]
    )
    return profile


@transaction.atomic
def set_user_active_status(
    *,
    target_user_id: int,
    admin_user: User,
    is_active: bool,
) -> User:
    """Activate or deactivate a user account. Admins cannot deactivate themselves."""
    target_user = User.objects.select_for_update().filter(pk=target_user_id).first()
    if target_user is None:
        raise NotFoundDomainError("User not found.")
    if target_user.pk == admin_user.pk and not is_active:
        raise ValidationDomainError(
            "You cannot deactivate your own account.",
            code="SELF_DEACTIVATION_NOT_ALLOWED",
        )
    target_user.is_active = is_active
    target_user.save(update_fields=["is_active"])

    # Keep linked POS/Scanner staff profile active status in sync
    if target_user.role == User.Role.POS and hasattr(target_user, "pos_account"):
        target_user.pos_account.is_active = is_active
        target_user.pos_account.save(update_fields=["is_active", "updated_at"])
    elif target_user.role == User.Role.SCANNER and hasattr(target_user, "scanner_account"):
        target_user.scanner_account.is_active = is_active
        target_user.scanner_account.save(update_fields=["is_active", "updated_at"])

    return target_user
