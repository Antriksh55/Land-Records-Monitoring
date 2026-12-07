from django.urls import path
from case_management import views

urlpatterns = [
    # RO dashboard stats
    path("ro-stats/",                              views.RODashboardStatsView.as_view()),
    # Escalated cases for DC
    path("escalated/",                             views.DCEscalatedCasesView.as_view()),
    # Govt land record search (demo stub)
    path("govt-land-record/",                      views.GovtLandRecordSearchView.as_view()),
    # Mutation enriched detail for officer
    path("mutation/<str:mutation_id>/detail/",     views.MutationOfficerDetailView.as_view()),
    # Dispute enriched detail for officer
    path("dispute/<str:dispute_id>/detail/",       views.DisputeOfficerDetailView.as_view()),
    # Survey record enriched detail
    path("survey/<str:survey_id>/detail/",         views.SurveyRecordDetailView.as_view()),
    # Case messaging
    path("<str:app_type>/<str:app_id>/messages/",  views.CaseMessageListView.as_view()),
    # Case remarks / officer findings
    path("<str:app_type>/<str:app_id>/remarks/",   views.CaseRemarksView.as_view()),
    # Escalate to DC
    path("<str:app_type>/<str:app_id>/escalate/",  views.EscalateToCollectorView.as_view()),
]
