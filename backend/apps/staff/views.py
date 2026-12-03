"""API views for organizer staff management, POS operations, and event stats."""

from typing import Any

from django.db.models import QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import filters, generics, status
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.bookings.models import Booking
from apps.common.exceptions import NotFoundDomainError
from apps.common.permissions import IsApprovedOrganizer, IsPOS
from apps.events.models import Event
from apps.staff.models import (
    POSAccount,
    POSAssignment,
    ScannerAccount,
    ScannerAssignment,
)
from apps.staff.serializers import (
    OrganizerEventStatsSerializer,
    POSEventSerializer,
    POSSaleCreateSerializer,
    POSSaleSerializer,
    StaffAccountCreateSerializer,
    StaffAccountSerializer,
    StaffAccountUpdateSerializer,
    StaffEventAssignmentSerializer,
)
from apps.staff.services import (
    create_pos_sale,
    create_staff_account,
    get_organizer_event_stats,
    get_pos_assigned_events_queryset,
    get_scoped_pos_sales_queryset,
    set_staff_event_assignments,
    update_staff_account,
)


class _BaseStaffAccountListCreateView(generics.ListCreateAPIView):
    """Shared list/create logic for organizer POS and Scanner accounts."""

    permission_classes = [IsApprovedOrganizer]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["is_active"]
    search_fields = ["user__email", "user__full_name"]
    ordering_fields = ["created_at", "is_active"]
    ordering = ["-created_at"]

    account_model: type[POSAccount] | type[ScannerAccount]
    staff_role: str

    def get_serializer_class(self) -> type[Any]:
        if self.request.method == "POST":
            return StaffAccountCreateSerializer
        return StaffAccountSerializer

    def get_queryset(self) -> QuerySet[Any]:
        return (
            self.account_model.objects.select_related("user", "organizer")
            .prefetch_related("assignments__event")
            .filter(organizer=self.request.user.organizer_profile)
        )

    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = StaffAccountCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account = create_staff_account(
            organizer=request.user.organizer_profile,
            role=self.staff_role,
            account_model=self.account_model,
            **serializer.validated_data,
        )
        account = self.get_queryset().get(pk=account.pk)
        return Response(
            StaffAccountSerializer(account).data,
            status=status.HTTP_201_CREATED,
        )


class _BaseStaffAccountDetailView(APIView):
    """Shared detail/update logic for organizer POS and Scanner accounts."""

    permission_classes = [IsApprovedOrganizer]
    account_model: type[POSAccount] | type[ScannerAccount]

    def _get_scoped_account(self, request: Request, pk: int) -> Any:
        account = (
            self.account_model.objects.select_related("user", "organizer")
            .prefetch_related("assignments__event")
            .filter(pk=pk, organizer=request.user.organizer_profile)
            .first()
        )
        if account is None:
            raise NotFoundDomainError("Staff account not found.")
        return account

    def get(self, request: Request, pk: int) -> Response:
        account = self._get_scoped_account(request, pk)
        return Response(StaffAccountSerializer(account).data, status=status.HTTP_200_OK)

    def patch(self, request: Request, pk: int) -> Response:
        serializer = StaffAccountUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        update_staff_account(
            account_id=pk,
            organizer=request.user.organizer_profile,
            account_model=self.account_model,
            **serializer.validated_data,
        )
        account = self._get_scoped_account(request, pk)
        return Response(StaffAccountSerializer(account).data, status=status.HTTP_200_OK)


class _BaseStaffAssignmentView(APIView):
    """Shared event assignment replacement for organizer POS and Scanner accounts."""

    permission_classes = [IsApprovedOrganizer]
    account_model: type[POSAccount] | type[ScannerAccount]
    assignment_model: type[POSAssignment] | type[ScannerAssignment]
    account_fk_name: str

    def put(self, request: Request, pk: int) -> Response:
        serializer = StaffEventAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        set_staff_event_assignments(
            account_id=pk,
            organizer=request.user.organizer_profile,
            account_model=self.account_model,
            assignment_model=self.assignment_model,
            account_fk_name=self.account_fk_name,
            event_ids=serializer.validated_data["event_ids"],
        )
        account = (
            self.account_model.objects.select_related("user", "organizer")
            .prefetch_related("assignments__event")
            .get(pk=pk)
        )
        return Response(StaffAccountSerializer(account).data, status=status.HTTP_200_OK)


@extend_schema(tags=["Organizer - Staff"])
class OrganizerPOSListCreateView(_BaseStaffAccountListCreateView):
    account_model = POSAccount
    staff_role = User.Role.POS

    @extend_schema(summary="List organizer POS accounts", responses={200: StaffAccountSerializer(many=True)})
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Create a POS account",
        request=StaffAccountCreateSerializer,
        responses={201: StaffAccountSerializer},
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().post(request, *args, **kwargs)


@extend_schema(tags=["Organizer - Staff"])
class OrganizerPOSDetailView(_BaseStaffAccountDetailView):
    account_model = POSAccount

    @extend_schema(summary="Retrieve POS account", responses={200: StaffAccountSerializer})
    def get(self, request: Request, pk: int) -> Response:
        return super().get(request, pk)

    @extend_schema(
        summary="Update POS account",
        request=StaffAccountUpdateSerializer,
        responses={200: StaffAccountSerializer},
    )
    def patch(self, request: Request, pk: int) -> Response:
        return super().patch(request, pk)


@extend_schema(tags=["Organizer - Staff"])
class OrganizerPOSAssignEventsView(_BaseStaffAssignmentView):
    account_model = POSAccount
    assignment_model = POSAssignment
    account_fk_name = "pos_account"

    @extend_schema(
        summary="Assign events to POS account",
        request=StaffEventAssignmentSerializer,
        responses={200: StaffAccountSerializer},
    )
    def put(self, request: Request, pk: int) -> Response:
        return super().put(request, pk)


@extend_schema(tags=["Organizer - Staff"])
class OrganizerScannerListCreateView(_BaseStaffAccountListCreateView):
    account_model = ScannerAccount
    staff_role = User.Role.SCANNER

    @extend_schema(summary="List organizer scanner accounts", responses={200: StaffAccountSerializer(many=True)})
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Create a scanner account",
        request=StaffAccountCreateSerializer,
        responses={201: StaffAccountSerializer},
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().post(request, *args, **kwargs)


@extend_schema(tags=["Organizer - Staff"])
class OrganizerScannerDetailView(_BaseStaffAccountDetailView):
    account_model = ScannerAccount

    @extend_schema(summary="Retrieve scanner account", responses={200: StaffAccountSerializer})
    def get(self, request: Request, pk: int) -> Response:
        return super().get(request, pk)

    @extend_schema(
        summary="Update scanner account",
        request=StaffAccountUpdateSerializer,
        responses={200: StaffAccountSerializer},
    )
    def patch(self, request: Request, pk: int) -> Response:
        return super().patch(request, pk)


@extend_schema(tags=["Organizer - Staff"])
class OrganizerScannerAssignEventsView(_BaseStaffAssignmentView):
    account_model = ScannerAccount
    assignment_model = ScannerAssignment
    account_fk_name = "scanner_account"

    @extend_schema(
        summary="Assign events to scanner account",
        request=StaffEventAssignmentSerializer,
        responses={200: StaffAccountSerializer},
    )
    def put(self, request: Request, pk: int) -> Response:
        return super().put(request, pk)


class OrganizerEventStatsView(APIView):
    """GET /api/organizer/events/{id}/stats/ : sales and check-in stats for own event."""

    permission_classes = [IsApprovedOrganizer]

    @extend_schema(
        tags=["Organizer - Events"],
        summary="Retrieve sales and attendance statistics for an event",
        responses={
            200: OrganizerEventStatsSerializer,
            404: OpenApiResponse(description="Event not found"),
        },
    )
    def get(self, request: Request, pk: int) -> Response:
        stats = get_organizer_event_stats(
            event_id=pk,
            organizer=request.user.organizer_profile,
        )
        return Response(stats, status=status.HTTP_200_OK)


class CanAccessPOSSales(BasePermission):
    """Allows ADMIN, POS, or APPROVED ORGANIZER on GET /api/pos/sales/."""

    code = "FORBIDDEN"
    message = "You do not have permission to view POS sales."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.role in (User.Role.ADMIN, User.Role.POS):
            return True
        if user.role == User.Role.ORGANIZER:
            org_perm = IsApprovedOrganizer()
            if org_perm.has_permission(request, view):
                return True
            self.code = org_perm.code
            self.message = org_perm.message
            return False
        return False


class POSEventListView(generics.ListAPIView):
    """GET /api/pos/events/ : events assigned to the authenticated POS account."""

    permission_classes = [IsPOS]
    serializer_class = POSEventSerializer

    def get_queryset(self) -> QuerySet[Event]:
        return get_pos_assigned_events_queryset(self.request.user)

    @extend_schema(
        tags=["Point of Sale"],
        summary="List events assigned to POS account",
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)


class POSSaleListCreateView(generics.ListCreateAPIView):
    """
    GET /api/pos/sales/ : list scoped POS sales (POS sees own only).
    POST /api/pos/sales/ : record a cash POS sale for an assigned event.
    """

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["event"]
    search_fields = ["reference", "event__title"]
    ordering_fields = ["created_at", "total_amount"]
    ordering = ["-created_at"]

    def get_permissions(self) -> list[Any]:
        if self.request.method == "POST":
            return [IsPOS()]
        return [CanAccessPOSSales()]

    def get_serializer_class(self) -> type[Any]:
        if self.request.method == "POST":
            return POSSaleCreateSerializer
        return POSSaleSerializer

    def get_queryset(self) -> QuerySet[Booking]:
        return get_scoped_pos_sales_queryset(self.request.user)

    @extend_schema(
        tags=["Point of Sale"],
        summary="List point-of-sale sales",
        responses={200: POSSaleSerializer(many=True)},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Point of Sale"],
        summary="Record a point-of-sale cash sale",
        request=POSSaleCreateSerializer,
        responses={
            201: POSSaleSerializer,
            400: OpenApiResponse(description="Validation error"),
            403: OpenApiResponse(description="POS not assigned or inactive"),
            409: OpenApiResponse(description="Sold out or cancelled event"),
        },
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = POSSaleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = create_pos_sale(
            user=request.user,
            event_id=serializer.validated_data["event_id"],
            items=serializer.validated_data["items"],
        )
        booking = get_scoped_pos_sales_queryset(request.user).get(pk=booking.pk)
        return Response(
            POSSaleSerializer(booking).data,
            status=status.HTTP_201_CREATED,
        )
