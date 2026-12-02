from django.urls import path
from documents import views

urlpatterns = [
    path("",                           views.DocumentListView.as_view()),
    path("stats/",                     views.DocumentStatsView.as_view()),
    path("my-parcels/",                views.MyParcelsView.as_view()),
    path("<str:doc_id>/",              views.DocumentDetailView.as_view()),
    path("<str:doc_id>/download/",     views.DocumentDownloadView.as_view()),
    path("<str:doc_id>/approve/",      views.ApproveDocumentView.as_view()),
    path("<str:doc_id>/reject/",       views.RejectDocumentView.as_view()),
    path("<str:doc_id>/verify/",       views.VerifyDocumentView.as_view()),  # legacy
]
