"""API views for listing, inspecting, and downloading electronic tickets."""

from typing import Any

from django.db.models import QuerySet
from django.http import HttpResponse
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import filters, generics, status
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.common.exceptions import NotFoundDomainError
from apps.common.permissions import IsApprovedOrganizer, IsScanner
from apps.events.models import Event
from apps.tickets.filters import TicketFilter
from apps.tickets.models import Ticket
from apps.tickets.serializers import (
    CheckInRecordSerializer,
    EventAttendanceResponseSerializer,
    ScannerEventSerializer,
    TicketSerializer,
    TicketValidateRequestSerializer,
    TicketValidateResponseSerializer,
)
from apps.tickets.services import (
    generate_qr_png_bytes,
    generate_ticket_pdf_bytes,
    get_event_attendance_data,
    get_scanner_assigned_events_queryset,
    get_scoped_tickets_queryset,
    validate_and_checkin_ticket,
)


class CanAccessTicketList(BasePermission):
    """Allows ADMIN, ATTENDEE, POS, or APPROVED ORGANIZER (blocks SCANNER)."""

    code = "FORBIDDEN"
    message = "You do not have permission to access tickets."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.role in (User.Role.ADMIN, User.Role.ATTENDEE, User.Role.POS):
            return True
        if user.role == User.Role.ORGANIZER:
            org_perm = IsApprovedOrganizer()
            if org_perm.has_permission(request, view):
                return True
            self.code = org_perm.code
            self.message = org_perm.message
            return False
        return False


class TicketListView(generics.ListAPIView):
    """GET /api/tickets/ : list electronic tickets scoped by the requester's role."""

    permission_classes = [CanAccessTicketList]
    serializer_class = TicketSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = TicketFilter
    search_fields = ["ticket_number", "event__title", "booking_item__booking__reference"]
    ordering_fields = ["issued_at", "status"]
    ordering = ["-issued_at"]

    def get_queryset(self) -> QuerySet[Ticket]:
        return get_scoped_tickets_queryset(self.request.user)

    @extend_schema(
        tags=["Tickets"],
        summary="List accessible electronic tickets",
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)


class TicketDetailView(APIView):
    """GET /api/tickets/{id}/ : retrieve a single scoped ticket."""

    permission_classes = [CanAccessTicketList]

    @extend_schema(
        tags=["Tickets"],
        summary="Retrieve electronic ticket details",
        responses={
            200: TicketSerializer,
            404: OpenApiResponse(description="Ticket not found"),
        },
    )
    def get(self, request: Request, pk: int) -> Response:
        ticket = get_scoped_tickets_queryset(request.user).filter(pk=pk).first()
        if ticket is None:
            raise NotFoundDomainError("Ticket not found.")
        return Response(TicketSerializer(ticket).data, status=status.HTTP_200_OK)


class TicketQRImageView(APIView):
    """GET /api/tickets/{id}/qr/ : PNG QR image encoding only the ticket qr_token."""

    permission_classes = [CanAccessTicketList]

    @extend_schema(
        tags=["Tickets"],
        summary="Get ticket QR code PNG",
        responses={
            200: OpenApiTypes.BINARY,
            404: OpenApiResponse(description="Ticket not found"),
        },
    )
    def get(self, request: Request, pk: int) -> HttpResponse:
        ticket = get_scoped_tickets_queryset(request.user).filter(pk=pk).first()
        if ticket is None:
            raise NotFoundDomainError("Ticket not found.")
        png_bytes = generate_qr_png_bytes(ticket.qr_token)
        return HttpResponse(png_bytes, content_type="image/png")


class TicketDownloadPDFView(APIView):
    """GET /api/tickets/{id}/download/ : downloadable PDF ticket."""

    permission_classes = [CanAccessTicketList]

    @extend_schema(
        tags=["Tickets"],
        summary="Download electronic ticket PDF",
        responses={
            200: OpenApiTypes.BINARY,
            404: OpenApiResponse(description="Ticket not found"),
        },
    )
    def get(self, request: Request, pk: int) -> HttpResponse:
        ticket = get_scoped_tickets_queryset(request.user).filter(pk=pk).first()
        if ticket is None:
            raise NotFoundDomainError("Ticket not found.")
        pdf_bytes = generate_ticket_pdf_bytes(ticket)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="ticket-{ticket.ticket_number}.pdf"'
        )
        return response


class TicketValidateView(APIView):
    """POST /api/tickets/validate/ : validate and check in a ticket atomically."""

    permission_classes = [IsScanner]

    @extend_schema(
        tags=["Scanner"],
        summary="Validate and check in a ticket",
        request=TicketValidateRequestSerializer,
        responses={
            200: TicketValidateResponseSerializer,
            403: OpenApiResponse(description="Scanner inactive or not assigned"),
            404: OpenApiResponse(description="Ticket not found"),
            409: OpenApiResponse(description="Already used, wrong event, or cancelled"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = TicketValidateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        http_status, result_code, message, ticket_payload, check_in_payload = (
            validate_and_checkin_ticket(
                scanner_user=request.user,
                ticket_identifier=serializer.validated_data["ticket_identifier"],
                event_id=serializer.validated_data.get("event_id"),
            )
        )
        body: dict[str, Any] = {
            "result": result_code,
            "message": message,
            "ticket": ticket_payload,
            "check_in": check_in_payload,
        }
        if http_status != status.HTTP_200_OK:
            body["error"] = {
                "code": result_code,
                "message": message,
                "details": {
                    k: v
                    for k, v in (
                        ("ticket", ticket_payload),
                        ("check_in", check_in_payload),
                    )
                    if v is not None
                },
            }
        return Response(body, status=http_status)


class ScannerEventListView(generics.ListAPIView):
    """GET /api/scanner/events/ : events assigned to the authenticated scanner."""

    permission_classes = [IsScanner]
    serializer_class = ScannerEventSerializer

    def get_queryset(self) -> QuerySet[Event]:
        return get_scanner_assigned_events_queryset(self.request.user)

    @extend_schema(
        tags=["Scanner"],
        summary="List events assigned to scanner account",
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)


class CanAccessAttendance(BasePermission):
    """Allows ADMIN, SCANNER, or APPROVED ORGANIZER to view attendance."""

    code = "FORBIDDEN"
    message = "You do not have permission to view attendance."

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.role in (User.Role.ADMIN, User.Role.SCANNER):
            return True
        if user.role == User.Role.ORGANIZER:
            org_perm = IsApprovedOrganizer()
            if org_perm.has_permission(request, view):
                return True
            self.code = org_perm.code
            self.message = org_perm.message
            return False
        return False


class EventAttendanceView(APIView):
    """GET /api/scanner/events/{id}/attendance/ : attendance records and counts."""

    permission_classes = [CanAccessAttendance]

    @extend_schema(
        tags=["Scanner"],
        summary="View attendance records for an event",
        responses={
            200: EventAttendanceResponseSerializer,
            403: OpenApiResponse(description="Forbidden"),
            404: OpenApiResponse(description="Event not found or not assigned"),
        },
    )
    def get(self, request: Request, pk: int) -> Response:
        event, summary, check_ins = get_event_attendance_data(
            event_id=pk,
            user=request.user,
        )
        return Response(
            {
                "event": {
                    "id": event.id,
                    "title": event.title,
                    "venue": event.venue,
                    "starts_at": event.starts_at,
                    "ends_at": event.ends_at,
                    "status": event.status,
                },
                "summary": summary,
                "check_ins": CheckInRecordSerializer(check_ins, many=True).data,
            },
            status=status.HTTP_200_OK,
        )
