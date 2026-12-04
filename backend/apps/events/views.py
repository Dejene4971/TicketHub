"""API views for event and ticket-type management."""

from typing import Any

from django.db.models import QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import filters, generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import NotFoundDomainError
from apps.common.permissions import IsAdmin, IsApprovedOrganizer
from apps.events.filters import EventFilter
from apps.events.models import Event, TicketType
from apps.events.serializers import (
    EventDetailSerializer,
    EventListSerializer,
    EventWriteSerializer,
    TicketTypePatchSerializer,
    TicketTypeSerializer,
    TicketTypeWriteSerializer,
)
from apps.events.services import (
    annotate_event_availability,
    cancel_event,
    create_event,
    create_ticket_type,
    delete_ticket_type,
    get_detail_visible_events_queryset,
    get_visible_events_queryset,
    publish_event,
    update_event,
    update_ticket_type,
)


class EventListCreateView(generics.ListCreateAPIView):
    """
    GET /api/events/ : list published events (or own events with ?scope=mine).
    POST /api/events/ : create a new draft event (approved organizer only).
    """

    parser_classes = [JSONParser, MultiPartParser, FormParser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = EventFilter
    search_fields = ["title"]
    ordering_fields = ["starts_at", "ends_at", "created_at", "title"]
    ordering = ["starts_at"]

    def get_permissions(self) -> list[Any]:
        if self.request.method == "POST":
            return [IsApprovedOrganizer()]
        return [AllowAny()]

    def get_serializer_class(self) -> type[Any]:
        if self.request.method == "POST":
            return EventWriteSerializer
        return EventListSerializer

    def get_queryset(self) -> QuerySet[Event]:
        scope = self.request.query_params.get("scope")
        return get_visible_events_queryset(self.request.user, scope=scope)

    @extend_schema(
        tags=["Events"],
        summary="List events",
        description="Lists published events by default. Organizers can pass scope=mine; Admins see all.",
        parameters=[
            OpenApiParameter(
                name="scope",
                type=str,
                required=False,
                description="Pass 'mine' as an organizer to list all your own events.",
            )
        ],
        responses={200: EventListSerializer(many=True)},
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Events"],
        summary="Create an event",
        request=EventWriteSerializer,
        responses={
            201: EventDetailSerializer,
            400: OpenApiResponse(description="Validation error"),
            403: OpenApiResponse(description="Approved organizer required"),
        },
    )
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = EventWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = create_event(
            organizer=request.user.organizer_profile,
            **serializer.validated_data,
        )
        return Response(
            EventDetailSerializer(event, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class OrganizerEventListView(generics.ListAPIView):
    """GET /api/organizer/events/ : list all events owned by the current approved organizer."""

    permission_classes = [IsApprovedOrganizer]
    serializer_class = EventListSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = EventFilter
    search_fields = ["title", "venue"]
    ordering_fields = ["starts_at", "ends_at", "created_at", "status"]
    ordering = ["-created_at"]

    def get_queryset(self) -> QuerySet[Event]:
        if getattr(self, "swagger_fake_view", False):
            return Event.objects.none()
        return annotate_event_availability(
            Event.objects.select_related("organizer__user").filter(
                organizer=self.request.user.organizer_profile
            )
        )

    @extend_schema(
        tags=["Organizer - Events"],
        summary="List organizer's own events",
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)


class AdminEventListView(generics.ListAPIView):
    """GET /api/admin/events/ : list all platform events for administrators."""

    permission_classes = [IsAdmin]
    serializer_class = EventListSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = EventFilter
    search_fields = ["title", "venue", "organizer__organization_name"]
    ordering_fields = ["starts_at", "created_at", "status"]
    ordering = ["-created_at"]

    def get_queryset(self) -> QuerySet[Event]:
        return annotate_event_availability(
            Event.objects.select_related("organizer__user").all()
        )

    @extend_schema(
        tags=["Admin - Events"],
        summary="List all events (Admin)",
    )
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().get(request, *args, **kwargs)


class EventDetailView(APIView):
    """
    GET /api/events/{id}/ : public for published; owner and admin for draft/cancelled.
    PATCH /api/events/{id}/ : owner only (approved organizer).
    """

    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self) -> list[Any]:
        if self.request.method == "PATCH":
            return [IsApprovedOrganizer()]
        return [AllowAny()]

    @extend_schema(
        tags=["Events"],
        summary="Retrieve event details",
        responses={
            200: EventDetailSerializer,
            404: OpenApiResponse(description="Event not found or outside visibility scope"),
        },
    )
    def get(self, request: Request, pk: int) -> Response:
        event = get_detail_visible_events_queryset(request.user).filter(pk=pk).first()
        if event is None:
            raise NotFoundDomainError("Event not found.")
        return Response(
            EventDetailSerializer(event, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Events"],
        summary="Update an event",
        request=EventWriteSerializer,
        responses={
            200: EventDetailSerializer,
            400: OpenApiResponse(description="Validation error"),
            403: OpenApiResponse(description="Approved organizer required"),
            404: OpenApiResponse(description="Event not found or not owned by organizer"),
            409: OpenApiResponse(description="Event is cancelled or ended"),
        },
    )
    def patch(self, request: Request, pk: int) -> Response:
        serializer = EventWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        event = update_event(
            event_id=pk,
            organizer=request.user.organizer_profile,
            **serializer.validated_data,
        )
        return Response(
            EventDetailSerializer(event, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class EventPublishView(APIView):
    """POST /api/events/{id}/publish/ : publish a DRAFT event owned by the organizer."""

    permission_classes = [IsApprovedOrganizer]

    @extend_schema(
        tags=["Events"],
        summary="Publish an event",
        request=None,
        responses={
            200: EventDetailSerializer,
            400: OpenApiResponse(description="Cannot publish without ticket types or past event"),
            403: OpenApiResponse(description="Approved organizer required"),
            404: OpenApiResponse(description="Event not found"),
            409: OpenApiResponse(description="Only DRAFT events can be published"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        event = publish_event(
            event_id=pk,
            organizer=request.user.organizer_profile,
        )
        return Response(
            EventDetailSerializer(event, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class EventCancelView(APIView):
    """POST /api/events/{id}/cancel/ : cancel an event owned by the organizer."""

    permission_classes = [IsApprovedOrganizer]

    @extend_schema(
        tags=["Events"],
        summary="Cancel an event",
        request=None,
        responses={
            200: EventDetailSerializer,
            403: OpenApiResponse(description="Approved organizer required"),
            404: OpenApiResponse(description="Event not found"),
            409: OpenApiResponse(description="Event is already cancelled"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        event = cancel_event(
            event_id=pk,
            organizer=request.user.organizer_profile,
        )
        return Response(
            EventDetailSerializer(event, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class EventTicketTypeListCreateView(APIView):
    """
    GET /api/events/{id}/ticket-types/ : list ticket types for a visible event.
    POST /api/events/{id}/ticket-types/ : create a ticket type (owner only).
    """

    def get_permissions(self) -> list[Any]:
        if self.request.method == "POST":
            return [IsApprovedOrganizer()]
        return [AllowAny()]

    @extend_schema(
        tags=["Ticket Types"],
        summary="List ticket types for an event",
        responses={
            200: TicketTypeSerializer(many=True),
            404: OpenApiResponse(description="Event not found"),
        },
    )
    def get(self, request: Request, pk: int) -> Response:
        event = get_detail_visible_events_queryset(request.user).filter(pk=pk).first()
        if event is None:
            raise NotFoundDomainError("Event not found.")
        ticket_types = TicketType.objects.select_related("event").filter(event=event)
        return Response(
            TicketTypeSerializer(ticket_types, many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Ticket Types"],
        summary="Create a ticket type",
        request=TicketTypeWriteSerializer,
        responses={
            201: TicketTypeSerializer,
            400: OpenApiResponse(description="Validation error"),
            403: OpenApiResponse(description="Approved organizer required"),
            404: OpenApiResponse(description="Event not found"),
            409: OpenApiResponse(description="Event is cancelled or ended"),
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        serializer = TicketTypeWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket_type = create_ticket_type(
            event_id=pk,
            organizer=request.user.organizer_profile,
            **serializer.validated_data,
        )
        return Response(
            TicketTypeSerializer(ticket_type).data,
            status=status.HTTP_201_CREATED,
        )


class EventTicketTypeDetailView(APIView):
    """
    PATCH /api/events/{id}/ticket-types/{ticket_type_id}/ : update ticket type (owner only).
    DELETE /api/events/{id}/ticket-types/{ticket_type_id}/ : delete if zero sales (owner only).
    """

    permission_classes = [IsApprovedOrganizer]

    @extend_schema(
        tags=["Ticket Types"],
        summary="Update a ticket type",
        request=TicketTypePatchSerializer,
        responses={
            200: TicketTypeSerializer,
            400: OpenApiResponse(description="Validation error"),
            403: OpenApiResponse(description="Approved organizer required"),
            404: OpenApiResponse(description="Ticket type not found"),
            409: OpenApiResponse(description="Event is cancelled or ended"),
        },
    )
    def patch(self, request: Request, pk: int, ticket_type_id: int) -> Response:
        serializer = TicketTypePatchSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        ticket_type = update_ticket_type(
            event_id=pk,
            ticket_type_id=ticket_type_id,
            organizer=request.user.organizer_profile,
            **serializer.validated_data,
        )
        return Response(
            TicketTypeSerializer(ticket_type).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Ticket Types"],
        summary="Delete an unsold ticket type",
        responses={
            204: OpenApiResponse(description="Deleted"),
            403: OpenApiResponse(description="Approved organizer required"),
            404: OpenApiResponse(description="Ticket type not found"),
            409: OpenApiResponse(description="Cannot delete ticket type with sales"),
        },
    )
    def delete(self, request: Request, pk: int, ticket_type_id: int) -> Response:
        delete_ticket_type(
            event_id=pk,
            ticket_type_id=ticket_type_id,
            organizer=request.user.organizer_profile,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
