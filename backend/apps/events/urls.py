"""URL routing for events and ticket types."""

from django.urls import path

from apps.events.views import (
    AdminEventListView,
    EventCancelView,
    EventDetailView,
    EventListCreateView,
    EventPublishView,
    EventTicketTypeDetailView,
    EventTicketTypeListCreateView,
    OrganizerEventListView,
)

urlpatterns = [
    path("events/", EventListCreateView.as_view(), name="event-list-create"),
    path("events/<int:pk>/", EventDetailView.as_view(), name="event-detail"),
    path("events/<int:pk>/publish/", EventPublishView.as_view(), name="event-publish"),
    path("events/<int:pk>/cancel/", EventCancelView.as_view(), name="event-cancel"),
    path(
        "events/<int:pk>/ticket-types/",
        EventTicketTypeListCreateView.as_view(),
        name="event-ticket-type-list-create",
    ),
    path(
        "events/<int:pk>/ticket-types/<int:ticket_type_id>/",
        EventTicketTypeDetailView.as_view(),
        name="event-ticket-type-detail",
    ),
    path("organizer/events/", OrganizerEventListView.as_view(), name="organizer-event-list"),
    path("admin/events/", AdminEventListView.as_view(), name="admin-event-list"),
]
