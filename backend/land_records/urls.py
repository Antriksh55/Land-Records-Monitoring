from django.urls import path
from land_records import views

urlpatterns = [
    path("states/", views.StateListView.as_view()),
    path("districts/", views.DistrictListView.as_view()),
    path("blocks/", views.BlockListView.as_view()),
    path("villages/", views.VillageListView.as_view()),
    path("villages/<str:village_id>/", views.VillageDetailView.as_view()),
    path("parcels/", views.ParcelListView.as_view()),
    path("parcels/<str:parcel_id>/", views.ParcelDetailView.as_view()),
    path("land-use-categories/", views.LandUseCategoryListView.as_view()),
]
