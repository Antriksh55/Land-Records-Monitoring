from django.urls import path
from analytics import views

urlpatterns = [
    path("dashboard/", views.DashboardSummaryView.as_view()),
    path("parcel-status/", views.ParcelStatusDistributionView.as_view()),
    path("parcels-by-land-use/", views.ParcelsByLandUseView.as_view()),
    path("mutations-over-time/", views.MutationsOverTimeView.as_view()),
    path("disputes-by-type/", views.DisputesByTypeView.as_view()),
    path("area-by-village/", views.AreaByVillageView.as_view()),
    path("audit-log-summary/", views.AuditLogSummaryView.as_view()),
    path("notifications/", views.NotificationsView.as_view()),
    path("notifications/<str:notification_id>/read/", views.MarkNotificationReadView.as_view()),
]
