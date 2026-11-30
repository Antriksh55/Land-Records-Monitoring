"""Analytics and notifications API views."""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from analytics.services.analytics_service import AnalyticsService
from accounts.permissions import IsAdmin, IsOfficerOrAdmin
from core.utils.responses import success, error


class DashboardSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        return success(data=AnalyticsService.dashboard_summary())


class ParcelStatusDistributionView(APIView):
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        return success(data=AnalyticsService.parcel_status_distribution())


class ParcelsByLandUseView(APIView):
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        return success(data=AnalyticsService.parcels_by_land_use())


class MutationsOverTimeView(APIView):
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        days = int(request.query_params.get("days", 30))
        return success(data=AnalyticsService.mutations_over_time(days=days))


class DisputesByTypeView(APIView):
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        return success(data=AnalyticsService.disputes_by_type())


class AreaByVillageView(APIView):
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        return success(data=AnalyticsService.area_distribution_by_village())


class AuditLogSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        days = int(request.query_params.get("days", 7))
        return success(data=AnalyticsService.audit_log_summary(days=days))


class NotificationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unread_only = request.query_params.get("unread_only", "false").lower() == "true"
        notifications = AnalyticsService.notifications_for_user(
            user_id=str(request.user.pk),
            unread_only=unread_only,
        )
        return success(data=notifications)


class MarkNotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, notification_id):
        AnalyticsService.mark_notification_read(notification_id)
        return success(message="Notification marked as read.")
