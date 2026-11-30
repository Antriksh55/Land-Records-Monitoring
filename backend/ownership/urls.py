from django.urls import path
from ownership import views

urlpatterns = [
    path("<str:parcel_id>/history/", views.OwnershipHistoryView.as_view()),
    path("<str:parcel_id>/current/", views.CurrentOwnerView.as_view()),
    path("<str:parcel_id>/transfer/", views.TransferOwnershipView.as_view()),
    path("<str:parcel_id>/initial/", views.InitialOwnershipView.as_view()),
]
