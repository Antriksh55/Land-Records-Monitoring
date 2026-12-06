"""Analytics views — role-scoped dashboards and independent oversight."""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from analytics.services.analytics_service import AnalyticsService
from accounts.permissions import IsAdmin, IsOfficerOrAdmin, officer_assigned_district_ids
from core.utils.responses import success, error, forbidden
from core.db.connection import get_db
from bson import ObjectId


class DashboardSummaryView(APIView):
    """
    Role-aware dashboard. Each role sees scoped data:
      admin/dc/ro  → platform/district stats
      surveyor     → own assignments
      citizen      → own records
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        role = request.user.role
        user_id = str(request.user.pk)

        district_ids = None
        if role in ("district_collector", "revenue_officer"):
            assigned = officer_assigned_district_ids(request.user)
            if assigned:
                district_ids = assigned

        data = AnalyticsService.dashboard_summary(
            role=role, user_id=user_id, district_ids=district_ids
        )
        return success(data=data)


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


class ParcelsByStateView(APIView):
    permission_classes = [IsAuthenticated, IsOfficerOrAdmin]

    def get(self, request):
        return success(data=AnalyticsService.parcels_by_state())


class AuditLogSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        days = int(request.query_params.get("days", 7))
        return success(data=AnalyticsService.audit_log_summary(days=days))


# ── Oversight / Independent monitoring (Admin only for demo) ──────────────────

class OversightSummaryView(APIView):
    """
    Independent oversight dashboard.
    Shows cross-role audit activity, security alerts, sensitive changes.
    Read-only. Admin role required (represents oversight authority in demo).
    """
    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        return success(data=AnalyticsService.oversight_summary())


class SecurityAlertsView(APIView):
    """List security alerts. Admin only."""
    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        resolved = request.query_params.get("resolved", "false").lower() == "true"
        page = int(request.query_params.get("page", 1))
        result = AnalyticsService.security_alerts_list(resolved=resolved, page=page)
        return success(data=result)

    def patch(self, request, alert_id):
        """Mark a security alert resolved."""
        db = get_db()
        db.security_alerts.update_one(
            {"_id": ObjectId(alert_id)},
            {"$set": {"resolved": True, "resolved_by": str(request.user.pk)}}
        )
        return success(message="Alert marked resolved.")


class AuditLogFullView(APIView):
    """Full audit log — admin oversight use only. Supports search by user, role, risk, date."""
    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):
        params = request.query_params
        result = AnalyticsService.audit_log_full(
            role_filter  = params.get("role"),
            risk_filter  = params.get("risk"),
            action_filter= params.get("action"),
            user_filter  = params.get("username"),
            days         = int(params.get("days", 7)),
            page         = int(params.get("page", 1)),
            page_size    = int(params.get("page_size", 50)),
        )
        return success(data=result)


# ── Notifications ─────────────────────────────────────────────────────────────

class NotificationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unread_only = request.query_params.get("unread_only", "false").lower() == "true"
        notifications = AnalyticsService.notifications_for_user(
            user_id=str(request.user.pk), unread_only=unread_only
        )
        return success(data=notifications)


class MarkNotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, notification_id):
        AnalyticsService.mark_notification_read(notification_id)
        return success(message="Notification marked as read.")
