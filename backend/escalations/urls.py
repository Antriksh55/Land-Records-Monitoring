from django.urls import path
from escalations import views

urlpatterns = [
    path("",                                views.EscalationListView.as_view()),
    path("summary/",                        views.EscalationSummaryView.as_view()),
    path("overdue/",                        views.OverdueListView.as_view()),
    path("policies/",                       views.PolicyListView.as_view()),
    path("scheduler-health/",              views.SchedulerHealthView.as_view()),
    path("history/<str:app_id>/",          views.EscalationHistoryForAppView.as_view()),
]
