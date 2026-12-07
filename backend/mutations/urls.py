from django.urls import path
from mutations import views

urlpatterns = [
    path("",                                     views.MutationListView.as_view()),
    path("types/",                               views.MutationTypesView.as_view()),
    path("<str:mutation_id>/",                   views.MutationDetailView.as_view()),
    path("<str:mutation_id>/history/",           views.MutationHistoryView.as_view()),
    path("<str:mutation_id>/flag-conflict/",     views.FlagConflictView.as_view()),
    path("<str:mutation_id>/request-document/",  views.RequestDocumentView.as_view()),
    path("<str:mutation_id>/respond-document/",  views.RespondDocumentView.as_view()),
]
