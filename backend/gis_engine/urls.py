from django.urls import path
from gis_engine import views

urlpatterns = [
    path("validate-geometry/", views.ValidateGeometryView.as_view()),
    path("calculate-area/", views.CalculateAreaView.as_view()),
    path("overlap-check/", views.OverlapCheckView.as_view()),
    path("parcels-within/", views.ParcelsWithinView.as_view()),
    path("parcels-intersecting/", views.ParcelsIntersectingView.as_view()),
    path("parcels-near/", views.ParcelsNearView.as_view()),
    path("feature-collection/", views.FeatureCollectionView.as_view()),
    path("villages/<str:village_id>/feature/", views.VillageFeatureView.as_view()),
    # Interactive parcel location
    path("parcel-location/<str:parcel_id>/", views.ParcelLocationView.as_view()),
    path("parcel-search/", views.ParcelSearchView.as_view()),
]
