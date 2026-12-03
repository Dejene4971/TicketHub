"""API views for online bookings and simulated payments."""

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
from apps.bookings.filters import BookingFilter
from apps.bookings.models import Booking
from apps.bookings.serializers import (
    BookingCreateSerializer,
    BookingDetailSerializer,
    BookingListSerializer,
    PaymentSerializer,
    SimulatePaymentResponseSerializer,
    SimulatePaymentSerializer,
)
from apps.bookings.services import (
    create_booking,
    get_scoped_bookings_queryset,
    initiate_payment,
    simulate_payment,
)
from apps.common.exceptions import NotFoundDomainError
from apps.common.permissions import IsApprovedOrganizer, IsAttendee


class CanAccessBookings(BasePermission):
    """Allows ADMIN, ATTENDEE, or APPROVED ORGANIZER for reading bookings."""

    code = "FORBIDDEN"
    message = "You do not have permission to access bookings."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.role in (User.Role.ADMIN, User.Role.ATTENDEE):
            return True
        if user.role == User.Role.ORGANIZER:
            org_perm = IsApprovedOrganizer()
            if org_perm.has_permission(request, view):
                return True
            self.code = org_perm.code
            self.message = org_perm.message
            return False
        return False


class BookingListCreateView(generics.ListCreateAPIView):
    """
    GET /api/bookings/ : list scoped bookings.
    POST /api/bookings/ : attendee creates an online booking.
    """

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = BookingFilter
    search_fields = ["reference", "event__title"]
    ordering_fields = ["created_at", "total_amount", "status"]
    ordering = ["-created_at"]

    def get_permissions(self) -> list[Any]:
        if self.request.method == "POST":
            return [IsAttendee()]
        return [CanAccessBookings()]

    def get_serializer_class(self) -> type[Any]:
        if self.request.method == "POST":
            return BookingCreateSerializer
        return BookingListSerializer

    def get_queryset(self) -> QuerySet[Booking]:
        return get_scoped_bookings_queryset(self.request.user)

    @extend_schema(
        tags=["Bookings"],
        summary="List accessible bookings",
        responses={200: BookingListSerializer(many=True)},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Bookings"],
        summary="Create an online booking",
        request=BookingCreateSerializer,
        responses={
            201: BookingDetailSerializer,
            400: OpenApiResponse(description="Validation error"),
            403: OpenApiResponse(description="Attendee role required"),
            404: OpenApiResponse(description="Event not found"),
            409: OpenApiResponse(description="Sold out, insufficient inventory, or cancelled event"),
        },
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = create_booking(
            user=request.user,
            event_id=serializer.validated_data["event_id"],
            items=serializer.validated_data["items"],
        )
        booking = get_scoped_bookings_queryset(request.user).get(pk=booking.pk)
        return Response(
            BookingDetailSerializer(booking).data,
            status=status.HTTP_201_CREATED,
        )


class BookingDetailView(APIView):
    """GET /api/bookings/{id}/ : retrieve booking details with items, payments, tickets."""

    permission_classes = [CanAccessBookings]

    @extend_schema(
        tags=["Bookings"],
        summary="Retrieve booking details",
        responses={
            200: BookingDetailSerializer,
            404: OpenApiResponse(description="Booking not found"),
        },
    )
    def get(self, request: Request, pk: int) -> Response:
        booking = get_scoped_bookings_queryset(request.user).filter(pk=pk).first()
        if booking is None:
            raise NotFoundDomainError("Booking not found.")
        return Response(BookingDetailSerializer(booking).data, status=status.HTTP_200_OK)


class InitiatePaymentView(APIView):
    """POST /api/bookings/{id}/payments/ : initiate a simulated payment for a booking."""

    permission_classes = [IsAttendee]

    @extend_schema(
        tags=["Payments"],
        summary="Initiate simulated payment",
        request=None,
        responses={
            200: PaymentSerializer,
            201: PaymentSerializer,
            404: OpenApiResponse(description="Booking not found"),
            409: OpenApiResponse(description="Booking already confirmed or invalid state"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        payment, created = initiate_payment(booking_id=pk, user=request.user)
        return Response(
            PaymentSerializer(payment).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class SimulatePaymentView(APIView):
    """POST /api/payments/{id}/simulate/ : simulate online payment success or failure."""

    permission_classes = [IsAttendee]

    @extend_schema(
        tags=["Payments"],
        summary="Simulate payment completion or failure",
        request=SimulatePaymentSerializer,
        responses={
            200: SimulatePaymentResponseSerializer,
            400: OpenApiResponse(description="Validation error"),
            404: OpenApiResponse(description="Payment not found"),
            409: OpenApiResponse(description="Event cancelled"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        serializer = SimulatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment, already_processed = simulate_payment(
            payment_id=pk,
            user=request.user,
            result=serializer.validated_data["result"],
        )
        booking = get_scoped_bookings_queryset(request.user).get(pk=payment.booking_id)
        code = (
            "PAYMENT_ALREADY_PROCESSED"
            if already_processed
            else (
                "PAYMENT_CONFIRMED"
                if payment.status == payment.Status.SUCCESS
                else "PAYMENT_FAILED"
            )
        )
        return Response(
            {
                "code": code,
                "already_processed": already_processed,
                "payment": PaymentSerializer(payment).data,
                "booking": BookingDetailSerializer(booking).data,
            },
            status=status.HTTP_200_OK,
        )
