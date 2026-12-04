"""API views for authentication, user profiles, and admin account management."""

from typing import Any

from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import filters, generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.models import OrganizerProfile, User
from apps.accounts.serializers import (
    ActiveUserTokenRefreshSerializer,
    AdminOrganizerRejectSerializer,
    AdminUserListSerializer,
    AdminUserUpdateSerializer,
    AttendeeRegisterSerializer,
    ChangePasswordSerializer,
    LoginResponseSerializer,
    LoginSerializer,
    LogoutSerializer,
    OrganizerProfileSerializer,
    OrganizerProfileUpdateSerializer,
    OrganizerRegisterSerializer,
    UserMeUpdateSerializer,
    UserSerializer,
)
from apps.accounts.services import (
    approve_organizer,
    authenticate_user,
    change_user_password,
    logout_user,
    register_attendee,
    register_organizer,
    reject_organizer,
    set_user_active_status,
)
from apps.accounts.throttles import LoginRateThrottle, RegisterRateThrottle
from apps.common.permissions import IsAdmin, IsApprovedOrganizer
from apps.common.serializers import ErrorEnvelopeSerializer


class AttendeeRegisterView(APIView):
    """Register a new attendee account."""

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Register an attendee",
        request=AttendeeRegisterSerializer,
        responses={
            201: UserSerializer,
            400: ErrorEnvelopeSerializer,
            429: ErrorEnvelopeSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        serializer = AttendeeRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = register_attendee(**serializer.validated_data)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class OrganizerRegisterView(APIView):
    """Register a new organizer account in PENDING approval state."""

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Register an organizer (pending approval)",
        request=OrganizerRegisterSerializer,
        responses={
            201: UserSerializer,
            400: ErrorEnvelopeSerializer,
            429: ErrorEnvelopeSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        serializer = OrganizerRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = register_organizer(**serializer.validated_data)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """Authenticate by email and password and return JWT tokens + user profile."""

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [LoginRateThrottle]

    def get_authenticate_header(self, request: Request) -> str:
        # Ensures DRF keeps 401 status (instead of coercing to 403) when
        # AuthenticationFailed is raised with authentication_classes = [].
        return 'Bearer realm="api"'

    @extend_schema(
        tags=["Authentication"],
        summary="Authenticate user and obtain JWT tokens",
        request=LoginSerializer,
        responses={
            200: LoginResponseSerializer,
            400: ErrorEnvelopeSerializer,
            401: ErrorEnvelopeSerializer,
            429: ErrorEnvelopeSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, access, refresh = authenticate_user(**serializer.validated_data)
        return Response(
            {
                "access": access,
                "refresh": refresh,
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """Blacklist a refresh token to invalidate the session."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Authentication"],
        summary="Log out and blacklist refresh token",
        request=LogoutSerializer,
        responses={
            204: OpenApiResponse(description="Logged out successfully"),
            400: OpenApiResponse(description="Invalid or expired refresh token"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        logout_user(
            refresh_token=serializer.validated_data["refresh"],
            user=request.user,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomTokenRefreshView(TokenRefreshView):
    """Refresh an expired access token using a valid refresh token."""

    permission_classes = [AllowAny]
    serializer_class = ActiveUserTokenRefreshSerializer

    @extend_schema(
        tags=["Authentication"],
        summary="Refresh JWT access token",
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().post(request, *args, **kwargs)


class MeView(APIView):
    """Retrieve or update the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Profile"],
        summary="Retrieve current user",
        responses={200: UserSerializer},
    )
    def get(self, request: Request) -> Response:
        user = User.objects.select_related("organizer_profile").get(pk=request.user.pk)
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Profile"],
        summary="Update current user profile",
        request=UserMeUpdateSerializer,
        responses={200: UserSerializer},
    )
    def patch(self, request: Request) -> Response:
        serializer = UserMeUpdateSerializer(
            instance=request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        user = User.objects.select_related("organizer_profile").get(pk=request.user.pk)
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)


class ChangePasswordView(APIView):
    """Allow an authenticated user to change their password."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Profile"],
        summary="Change current user password",
        request=ChangePasswordSerializer,
        responses={
            204: OpenApiResponse(description="Password updated"),
            400: OpenApiResponse(description="Validation error"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={"user": request.user},
        )
        serializer.is_valid(raise_exception=True)
        change_user_password(
            user=request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrganizerProfileView(APIView):
    """Retrieve or update the authenticated approved organizer's profile."""

    permission_classes = [IsApprovedOrganizer]

    @extend_schema(
        tags=["Organizer"],
        summary="Retrieve approved organizer profile",
        responses={
            200: OrganizerProfileSerializer,
            403: OpenApiResponse(description="Forbidden or organizer not approved"),
        },
    )
    def get(self, request: Request) -> Response:
        profile = OrganizerProfile.objects.select_related("user", "reviewed_by").get(
            user=request.user
        )
        return Response(OrganizerProfileSerializer(profile).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Organizer"],
        summary="Update approved organizer profile",
        request=OrganizerProfileUpdateSerializer,
        responses={
            200: OrganizerProfileSerializer,
            403: OpenApiResponse(description="Forbidden or organizer not approved"),
        },
    )
    def patch(self, request: Request) -> Response:
        profile = OrganizerProfile.objects.select_related("user", "reviewed_by").get(
            user=request.user
        )
        serializer = OrganizerProfileUpdateSerializer(
            instance=profile,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(OrganizerProfileSerializer(profile).data, status=status.HTTP_200_OK)


@extend_schema(
    tags=["Admin - Organizers"],
    summary="List organizer profiles",
)
class AdminOrganizerListView(generics.ListAPIView):
    """Admin endpoint to list, filter, and search organizer profiles."""

    permission_classes = [IsAdmin]
    serializer_class = OrganizerProfileSerializer
    queryset = OrganizerProfile.objects.select_related("user", "reviewed_by").all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status"]
    search_fields = ["organization_name", "user__email", "user__full_name"]
    ordering_fields = ["created_at", "status", "organization_name"]
    ordering = ["-created_at"]


class AdminOrganizerApproveView(APIView):
    """Admin endpoint to approve an organizer registration request."""

    permission_classes = [IsAdmin]

    @extend_schema(
        tags=["Admin - Organizers"],
        summary="Approve an organizer",
        request=None,
        responses={
            200: OrganizerProfileSerializer,
            404: OpenApiResponse(description="Organizer profile not found"),
            409: OpenApiResponse(description="Already approved"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        profile = approve_organizer(profile_id=pk, admin_user=request.user)
        return Response(OrganizerProfileSerializer(profile).data, status=status.HTTP_200_OK)


class AdminOrganizerRejectView(APIView):
    """Admin endpoint to reject an organizer registration request."""

    permission_classes = [IsAdmin]

    @extend_schema(
        tags=["Admin - Organizers"],
        summary="Reject an organizer",
        request=AdminOrganizerRejectSerializer,
        responses={
            200: OrganizerProfileSerializer,
            404: OpenApiResponse(description="Organizer profile not found"),
            409: OpenApiResponse(description="Already rejected"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        serializer = AdminOrganizerRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = reject_organizer(
            profile_id=pk,
            admin_user=request.user,
            note=serializer.validated_data.get("note", ""),
        )
        return Response(OrganizerProfileSerializer(profile).data, status=status.HTTP_200_OK)


@extend_schema(
    tags=["Admin - Users"],
    summary="List all users",
)
class AdminUserListView(generics.ListAPIView):
    """Admin endpoint to list and filter platform user accounts."""

    permission_classes = [IsAdmin]
    serializer_class = AdminUserListSerializer
    queryset = User.objects.all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["role", "is_active"]
    search_fields = ["email", "full_name"]
    ordering_fields = ["date_joined", "email", "role"]
    ordering = ["-date_joined"]


class AdminUserUpdateView(APIView):
    """Admin endpoint to activate or deactivate a user account."""

    permission_classes = [IsAdmin]

    @extend_schema(
        tags=["Admin - Users"],
        summary="Activate or deactivate a user account",
        request=AdminUserUpdateSerializer,
        responses={
            200: AdminUserListSerializer,
            400: OpenApiResponse(description="Validation error"),
            404: OpenApiResponse(description="User not found"),
        },
    )
    def patch(self, request: Request, pk: int) -> Response:
        serializer = AdminUserUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated_user = set_user_active_status(
            target_user_id=pk,
            admin_user=request.user,
            is_active=serializer.validated_data["is_active"],
        )
        return Response(
            AdminUserListSerializer(updated_user).data,
            status=status.HTTP_200_OK,
        )
