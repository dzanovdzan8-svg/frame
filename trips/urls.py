from django.urls import path

from . import views

app_name = "trips"

urlpatterns = [
    path("", views.TripListView.as_view(), name="list"),
    path("create/", views.TripCreateView.as_view(), name="create"),
    path(
        "available/", views.AvailableTripsView.as_view(), name="available"
    ),
    path("<slug:slug>/", views.TripDetailView.as_view(), name="detail"),
    path(
        "<slug:slug>/edit/", views.TripUpdateView.as_view(), name="edit"
    ),
]
