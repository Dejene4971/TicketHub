"""API views for organizer balances, payout accounts/requests, ledger, and platform settings."""

from typing import Any

from django.db.models import QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import filters, generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import OrganizerProfile
from apps.common.exceptions import NotFoundDomainError
from apps.common.permissions import IsAdmin, IsApprovedOrganizer
from apps.finance.filters import FinancialTransactionFilter, PayoutRequestFilter
from apps.finance.models import (
    FinancialTransaction,
    PayoutAccount,
    PayoutRequest,
    PlatformSettings,
)
from apps.finance.serializers import (
    AdminPayoutDecisionSerializer,
    BalanceSerializer,
    FinancialTransactionSerializer,
    PayoutAccountSerializer,
    PayoutAccountWriteSerializer,
    PayoutRequestCreateSerializer,
    PayoutRequestSerializer,
    PlatformSettingsSerializer,
    PlatformSettingsUpdateSerializer,
)
from apps.finance.services import (
    approve_payout_request,
    create_payout_account,
    delete_payout_account,
    get_organizer_balance,
    reject_payout_request,
    submit_payout_request,
    update_payout_account,
    update_platform_settings,
)


class OrganizerBalanceView(APIView):
    """GET /api/organizer/balance/ : current organizer's computed balance summary."""

    permission_classes = [IsApprovedOrganizer]

    @extend_schema(
        tags=["Organizer - Finance"],
        summary="Retrieve organizer balance",
        responses={200: BalanceSerializer},
    )
    def get(self, request: Request) -> Response:
        balance = get_organizer_balance(request.user.organizer_profile)
        return Response(BalanceSerializer(balance).data, status=status.HTTP_200_OK)


class OrganizerPayoutAccountListCreateView(generics.ListCreateAPIView):
    """GET|POST /api/organizer/payout-accounts/ : manage own payout accounts."""

    permission_classes = [IsApprovedOrganizer]

    def get_serializer_class(self) -> type[Any]:
        if self.request.method == "POST":
            return PayoutAccountWriteSerializer
        return PayoutAccountSerializer

    def get_queryset(self) -> QuerySet[PayoutAccount]:
        if getattr(self, "swagger_fake_view", False):
            return PayoutAccount.objects.none()
        return PayoutAccount.objects.filter(organizer=self.request.user.organizer_profile)

    @extend_schema(
        tags=["Organizer - Finance"],
        summary="List organizer payout accounts",
        responses={200: PayoutAccountSerializer(many=True)},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Organizer - Finance"],
        summary="Create a payout account",
        request=PayoutAccountWriteSerializer,
        responses={201: PayoutAccountSerializer},
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = PayoutAccountWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account = create_payout_account(
            organizer=request.user.organizer_profile,
            **serializer.validated_data,
        )
        return Response(
            PayoutAccountSerializer(account).data,
            status=status.HTTP_201_CREATED,
        )


class OrganizerPayoutAccountDetailView(APIView):
    """GET|PATCH|DELETE /api/organizer/payout-accounts/{id}/ : manage single payout account."""

    permission_classes = [IsApprovedOrganizer]

    @extend_schema(
        tags=["Organizer - Finance"],
        summary="Retrieve payout account",
        responses={200: PayoutAccountSerializer},
    )
    def get(self, request: Request, pk: int) -> Response:
        account = PayoutAccount.objects.filter(
            pk=pk, organizer=request.user.organizer_profile
        ).first()
        if account is None:
            raise NotFoundDomainError("Payout account not found.")
        return Response(PayoutAccountSerializer(account).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Organizer - Finance"],
        summary="Update payout account",
        request=PayoutAccountWriteSerializer,
        responses={200: PayoutAccountSerializer},
    )
    def patch(self, request: Request, pk: int) -> Response:
        serializer = PayoutAccountWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        account = update_payout_account(
            account_id=pk,
            organizer=request.user.organizer_profile,
            **serializer.validated_data,
        )
        return Response(PayoutAccountSerializer(account).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Organizer - Finance"],
        summary="Delete unused payout account",
        responses={
            204: OpenApiResponse(description="Deleted"),
            409: OpenApiResponse(description="Payout account is in use"),
        },
    )
    def delete(self, request: Request, pk: int) -> Response:
        delete_payout_account(
            account_id=pk,
            organizer=request.user.organizer_profile,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrganizerPayoutListCreateView(generics.ListCreateAPIView):
    """GET|POST /api/organizer/payouts/ : list own payout requests or submit a new one."""

    permission_classes = [IsApprovedOrganizer]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_class = PayoutRequestFilter
    ordering_fields = ["requested_at", "amount", "status"]
    ordering = ["-requested_at"]

    def get_serializer_class(self) -> type[Any]:
        if self.request.method == "POST":
            return PayoutRequestCreateSerializer
        return PayoutRequestSerializer

    def get_queryset(self) -> QuerySet[PayoutRequest]:
        if getattr(self, "swagger_fake_view", False):
            return PayoutRequest.objects.none()
        return PayoutRequest.objects.select_related(
            "organizer", "payout_account", "reviewed_by"
        ).filter(organizer=self.request.user.organizer_profile)

    @extend_schema(
        tags=["Organizer - Finance"],
        summary="List organizer payout requests",
        responses={200: PayoutRequestSerializer(many=True)},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Organizer - Finance"],
        summary="Submit a payout request",
        request=PayoutRequestCreateSerializer,
        responses={
            201: PayoutRequestSerializer,
            400: OpenApiResponse(description="Insufficient balance or validation error"),
            404: OpenApiResponse(description="Payout account not found"),
        },
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = PayoutRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payout = submit_payout_request(
            organizer=request.user.organizer_profile,
            payout_account_id=serializer.validated_data["payout_account_id"],
            amount=serializer.validated_data["amount"],
        )
        payout = self.get_queryset().get(pk=payout.pk)
        return Response(
            PayoutRequestSerializer(payout).data,
            status=status.HTTP_201_CREATED,
        )


@extend_schema(
    tags=["Organizer - Finance"],
    summary="List organizer financial ledger transactions",
)
class OrganizerTransactionListView(generics.ListAPIView):
    """GET /api/organizer/transactions/ : own append-only ledger rows."""

    permission_classes = [IsApprovedOrganizer]
    serializer_class = FinancialTransactionSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_class = FinancialTransactionFilter
    ordering_fields = ["created_at", "amount", "type"]
    ordering = ["-created_at", "-id"]

    def get_queryset(self) -> QuerySet[FinancialTransaction]:
        if getattr(self, "swagger_fake_view", False):
            return FinancialTransaction.objects.none()
        return FinancialTransaction.objects.select_related(
            "organizer", "booking", "event", "payout_request"
        ).filter(organizer=self.request.user.organizer_profile)


@extend_schema(
    tags=["Admin - Finance"],
    summary="List all payout requests",
)
class AdminPayoutListView(generics.ListAPIView):
    """GET /api/admin/payouts/ : list and filter all organizer payout requests."""

    permission_classes = [IsAdmin]
    serializer_class = PayoutRequestSerializer
    queryset = PayoutRequest.objects.select_related(
        "organizer", "payout_account", "reviewed_by"
    ).all()
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_class = PayoutRequestFilter
    ordering_fields = ["requested_at", "amount", "status"]
    ordering = ["-requested_at"]


class AdminPayoutApproveView(APIView):
    """POST /api/admin/payouts/{id}/approve/ : approve a pending payout request."""

    permission_classes = [IsAdmin]

    @extend_schema(
        tags=["Admin - Finance"],
        summary="Approve a payout request",
        request=AdminPayoutDecisionSerializer,
        responses={
            200: PayoutRequestSerializer,
            404: OpenApiResponse(description="Payout request not found"),
            409: OpenApiResponse(description="Already processed or insufficient balance"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        serializer = AdminPayoutDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payout = approve_payout_request(
            payout_request_id=pk,
            admin_user=request.user,
            admin_notes=serializer.validated_data.get("admin_notes", ""),
        )
        return Response(PayoutRequestSerializer(payout).data, status=status.HTTP_200_OK)


class AdminPayoutRejectView(APIView):
    """POST /api/admin/payouts/{id}/reject/ : reject a pending payout request."""

    permission_classes = [IsAdmin]

    @extend_schema(
        tags=["Admin - Finance"],
        summary="Reject a payout request",
        request=AdminPayoutDecisionSerializer,
        responses={
            200: PayoutRequestSerializer,
            404: OpenApiResponse(description="Payout request not found"),
            409: OpenApiResponse(description="Already processed"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        serializer = AdminPayoutDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payout = reject_payout_request(
            payout_request_id=pk,
            admin_user=request.user,
            admin_notes=serializer.validated_data.get("admin_notes", ""),
        )
        return Response(PayoutRequestSerializer(payout).data, status=status.HTTP_200_OK)


@extend_schema(
    tags=["Admin - Finance"],
    summary="List all platform financial transactions",
)
class AdminTransactionListView(generics.ListAPIView):
    """GET /api/admin/transactions/ : all ledger rows across organizers."""

    permission_classes = [IsAdmin]
    serializer_class = FinancialTransactionSerializer
    queryset = FinancialTransaction.objects.select_related(
        "organizer", "booking", "event", "payout_request"
    ).all()
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_class = FinancialTransactionFilter
    ordering_fields = ["created_at", "amount", "type"]
    ordering = ["-created_at", "-id"]


class AdminOrganizerBalanceView(APIView):
    """GET /api/admin/organizers/{id}/balance/ : balance summary for an organizer."""

    permission_classes = [IsAdmin]

    @extend_schema(
        tags=["Admin - Finance"],
        summary="Retrieve balance for a specific organizer",
        responses={
            200: BalanceSerializer,
            404: OpenApiResponse(description="Organizer not found"),
        },
    )
    def get(self, request: Request, pk: int) -> Response:
        organizer = OrganizerProfile.objects.filter(pk=pk).first()
        if organizer is None:
            raise NotFoundDomainError("Organizer profile not found.")
        balance = get_organizer_balance(organizer)
        return Response(BalanceSerializer(balance).data, status=status.HTTP_200_OK)


class AdminPlatformSettingsView(APIView):
    """GET|PATCH /api/admin/platform-settings/ : view or update platform fee percent."""

    permission_classes = [IsAdmin]

    @extend_schema(
        tags=["Admin - Finance"],
        summary="Retrieve platform settings",
        responses={200: PlatformSettingsSerializer},
    )
    def get(self, request: Request) -> Response:
        settings_obj = PlatformSettings.get_solo()
        return Response(
            PlatformSettingsSerializer(settings_obj).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Admin - Finance"],
        summary="Update platform fee percentage (applies to future sales only)",
        request=PlatformSettingsUpdateSerializer,
        responses={200: PlatformSettingsSerializer},
    )
    def patch(self, request: Request) -> Response:
        serializer = PlatformSettingsUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        settings_obj = update_platform_settings(
            fee_percent=serializer.validated_data["fee_percent"],
            admin_user=request.user,
        )
        return Response(
            PlatformSettingsSerializer(settings_obj).data,
            status=status.HTTP_200_OK,
        )
