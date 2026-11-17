from django.urls import path

from . import views

app_name = "notes"

urlpatterns = [
    path("", views.notes, name="list"),
    path("create/", views.note_create, name="create"),
    path("statistics/", views.statistics, name="statistics"),
    path("<int:note_id>/", views.note_detail, name="detail"),
    path("<int:note_id>/edit/", views.note_edit, name="edit"),
    path("<int:note_id>/archive/", views.note_archive, name="archive"),
    path("<int:note_id>/delete/", views.note_delete, name="delete"),
]
