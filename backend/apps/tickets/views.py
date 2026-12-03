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
from apps.common.permissions import IsApprovedOrganizer
from apps.tickets.filters import TicketFilter
from apps.tickets.models import Ticket
from apps.tickets.serializers import TicketSerializer
from apps.tickets.services import (
    generate_qr_png_bytes,
    generate_ticket_pdf_bytes,
    get_scoped_tickets_queryset,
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
