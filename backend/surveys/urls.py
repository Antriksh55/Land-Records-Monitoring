from django.urls import path
from surveys import views

urlpatterns = [
    path("assignments/", views.AssignmentListView.as_view()),
    path("records/", views.SurveyRecordListView.as_view()),
    path("records/<str:survey_id>/", views.SurveyRecordDetailView.as_view()),
    path("records/<str:survey_id>/approve/", views.ApproveSurveyView.as_view()),
]
