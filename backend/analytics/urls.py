from django.urls import path
from analytics import views

urlpatterns = [
    path("dashboard/",             views.DashboardSummaryView.as_view()),
    path("parcel-status/",         views.ParcelStatusDistributionView.as_view()),
    path("parcels-by-land-use/",   views.ParcelsByLandUseView.as_view()),
    path("mutations-over-time/",   views.MutationsOverTimeView.as_view()),
    path("disputes-by-type/",      views.DisputesByTypeView.as_view()),
    path("area-by-village/",       views.AreaByVillageView.as_view()),
    path("parcels-by-state/",      views.ParcelsByStateView.as_view()),
    path("audit-log-summary/",     views.AuditLogSummaryView.as_view()),
    # Oversight
    path("oversight/",             views.OversightSummaryView.as_view()),
    path("oversight/audit-log/",   views.AuditLogFullView.as_view()),
    path("security-alerts/",       views.SecurityAlertsView.as_view()),
    path("security-alerts/<str:alert_id>/", views.SecurityAlertsView.as_view()),
    # Notifications
    path("notifications/",         views.NotificationsView.as_view()),
    path("notifications/<str:notification_id>/read/", views.MarkNotificationReadView.as_view()),
]
