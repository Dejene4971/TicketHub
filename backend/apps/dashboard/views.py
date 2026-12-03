"""Role-specific dashboard API view."""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.common.permissions import IsApprovedOrganizer
from apps.dashboard.services import (
    get_admin_dashboard,
    get_attendee_dashboard,
    get_organizer_dashboard,
    get_pos_dashboard,
    get_scanner_dashboard,
)


class DashboardResponseSerializer(serializers.Serializer):
    """Role-specific dashboard payload schema (fields vary by authenticated role)."""

    role = serializers.CharField()
    total_events = serializers.IntegerField(required=False)
    total_tickets_sold = serializers.IntegerField(required=False)
    online_sales = serializers.IntegerField(required=False)
    pos_sales = serializers.IntegerField(required=False)
    gross_revenue = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    platform_fees = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    net_payable_income = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    pending_payout_requests = serializers.IntegerField(required=False)
    approved_payouts = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    available_balance = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)


class DashboardView(APIView):
    """GET /api/dashboard/ : retrieve role-specific dashboard metrics."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Dashboard"],
        summary="Retrieve role-specific dashboard data",
        responses={
            200: DashboardResponseSerializer,
            403: OpenApiResponse(description="Organizer not approved or forbidden"),
        },
    )
    def get(self, request: Request) -> Response:
        user = request.user
        if user.role == User.Role.ADMIN:
            data = get_admin_dashboard()
        elif user.role == User.Role.ORGANIZER:
            perm = IsApprovedOrganizer()
            if not perm.has_permission(request, self):
                raise PermissionDenied(detail=perm.message, code=perm.code)
            data = get_organizer_dashboard(user.organizer_profile)
        elif user.role == User.Role.POS:
            data = get_pos_dashboard(user)
        elif user.role == User.Role.SCANNER:
            data = get_scanner_dashboard(user)
        elif user.role == User.Role.ATTENDEE:
            data = get_attendee_dashboard(user)
        else:
            raise PermissionDenied("Unsupported role.")
        return Response(data, status=status.HTTP_200_OK)
