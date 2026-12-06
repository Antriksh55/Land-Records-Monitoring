from django.urls import path
from disputes import views

urlpatterns = [
    path("", views.DisputeListView.as_view()),
    path("types/", views.DisputeTypesView.as_view()),
    path("<str:dispute_id>/", views.DisputeDetailView.as_view()),
    path("<str:dispute_id>/history/", views.DisputeHistoryView.as_view()),
]
