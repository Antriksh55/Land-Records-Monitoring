from django.urls import path
from public_api import views

urlpatterns = [
    path("stats/",                              views.PublicStatsView.as_view()),
    path("parcels/search/",                     views.PublicParcelSearchView.as_view()),
    path("parcels/<str:identifier>/",           views.PublicParcelDetailView.as_view()),
    path("parcels/<str:identifier>/geometry/",  views.PublicParcelGeometryView.as_view()),
    path("track/",                              views.PublicTrackRequestView.as_view()),
]
