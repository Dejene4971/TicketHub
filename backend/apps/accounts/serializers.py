"""Serializers for authentication, user profiles, and admin organizer management."""

from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ObjectDoesNotExist
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import OrganizerProfile, User


class OrganizerProfileBriefSerializer(serializers.ModelSerializer):
    """Read-only organizer profile summary embedded on user responses."""

    class Meta:
        model = OrganizerProfile
        fields = (
            "id",
            "organization_name",
            "phone",
            "description",
            "status",
            "reviewed_at",
            "rejection_note",
            "created_at",
        )
        read_only_fields = fields


class UserSerializer(serializers.ModelSerializer):
    """Public representation of the authenticated user."""

    organizer_status = serializers.SerializerMethodField()
    organizer_profile = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "is_active",
            "date_joined",
            "organizer_status",
            "organizer_profile",
        )
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.STR)
    def get_organizer_status(self, obj: User) -> str | None:
        if obj.role != User.Role.ORGANIZER:
            return None
        try:
            return obj.organizer_profile.status
        except ObjectDoesNotExist:
            return None

    @extend_schema_field(OrganizerProfileBriefSerializer)
    def get_organizer_profile(self, obj: User) -> dict[str, Any] | None:
        if obj.role != User.Role.ORGANIZER:
            return None
        try:
            profile = obj.organizer_profile
        except ObjectDoesNotExist:
            return None
        return OrganizerProfileBriefSerializer(profile).data


class AttendeeRegisterSerializer(serializers.Serializer):
    """Serializer for attendee self-registration. Client-sent roles are ignored."""

    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    full_name = serializers.CharField(max_length=255)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class OrganizerRegisterSerializer(serializers.Serializer):
    """Serializer for organizer registration (creates PENDING profile)."""

    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    full_name = serializers.CharField(max_length=255)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    organization_name = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class LoginSerializer(serializers.Serializer):
    """Serializer for email + password login."""

    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})


class LoginResponseSerializer(serializers.Serializer):
    """Response schema for login endpoint."""

    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()


class LogoutSerializer(serializers.Serializer):
    """Serializer for refresh token blacklisting on logout."""

    refresh = serializers.CharField()


class UserMeUpdateSerializer(serializers.ModelSerializer):
    """Allows users to update only safe personal profile fields."""

    class Meta:
        model = User
        fields = ("full_name", "phone")


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer for authenticated password change."""

    current_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})

    def validate_new_password(self, value: str) -> str:
        user = self.context.get("user")
        try:
            validate_password(value, user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class OrganizerProfileSerializer(serializers.ModelSerializer):
    """Detailed organizer profile serializer for organizer and admin views."""

    user_id = serializers.IntegerField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    is_active = serializers.BooleanField(source="user.is_active", read_only=True)
    reviewed_by_email = serializers.EmailField(
        source="reviewed_by.email", read_only=True, default=None
    )

    class Meta:
        model = OrganizerProfile
        fields = (
            "id",
            "user_id",
            "email",
            "full_name",
            "is_active",
            "organization_name",
            "phone",
            "description",
            "status",
            "reviewed_by_email",
            "reviewed_at",
            "rejection_note",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class OrganizerProfileUpdateSerializer(serializers.ModelSerializer):
    """Allows approved organizers to update their business details only."""

    class Meta:
        model = OrganizerProfile
        fields = ("organization_name", "phone", "description")


class AdminOrganizerRejectSerializer(serializers.Serializer):
    """Optional rejection note supplied by admin."""

    note = serializers.CharField(required=False, allow_blank=True, default="")


class AdminUserListSerializer(serializers.ModelSerializer):
    """Admin view of platform users."""

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "is_active",
            "date_joined",
            "last_login",
        )
        read_only_fields = fields


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    """Admin account activation/deactivation payload."""

    class Meta:
        model = User
        fields = ("is_active",)


class ActiveUserTokenRefreshSerializer(TokenRefreshSerializer):
    """Rejects token refreshes if the underlying user account has been deactivated."""

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        try:
            refresh = RefreshToken(attrs["refresh"])
        except TokenError as exc:
            raise InvalidToken(str(exc)) from exc
        user_id = refresh.get("user_id")
        if not User.objects.filter(pk=user_id, is_active=True).exists():
            raise AuthenticationFailed("User account is inactive.")
        return super().validate(attrs)
