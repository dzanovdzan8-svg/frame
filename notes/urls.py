from django.urls import path

from . import views

app_name = "notes"

urlpatterns = [
    path("", views.NoteListView.as_view(), name="list"),
    path("create/", views.NoteCreateView.as_view(), name="create"),
    path("statistics/", views.StatisticsView.as_view(), name="statistics"),
    path("<int:note_id>/", views.NoteDetailView.as_view(), name="detail"),
    path(
        "<int:note_id>/edit/", views.NoteUpdateView.as_view(), name="edit"
    ),
    path("<int:note_id>/archive/", views.note_archive, name="archive"),
    path(
        "<int:note_id>/delete/",
        views.NoteDeleteView.as_view(),
        name="delete",
    ),
]
