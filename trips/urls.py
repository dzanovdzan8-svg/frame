from django.urls import path

from . import views

app_name = "trips"

urlpatterns = [
    path("", views.trips, name="list"),
    path("create/", views.trip_create, name="create"),
    path("available/", views.available_trips, name="available"),
    path("<slug:slug>/", views.trip_detail, name="detail"),
    path("<slug:slug>/edit/", views.trip_edit, name="edit"),
]
