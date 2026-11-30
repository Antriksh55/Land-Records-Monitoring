from django.urls import path
from documents import views

urlpatterns = [
    path("", views.DocumentListView.as_view()),
    path("<str:doc_id>/", views.DocumentDetailView.as_view()),
    path("<str:doc_id>/verify/", views.VerifyDocumentView.as_view()),
]
