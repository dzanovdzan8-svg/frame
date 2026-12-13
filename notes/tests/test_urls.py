"""Маршруты приложения notes."""
import pytest
from django.urls import resolve, reverse

from notes import views


@pytest.mark.parametrize(
    "name, args, url",
    [
        ("notes:list", [], "/notes/"),
        ("notes:create", [], "/notes/create/"),
        ("notes:statistics", [], "/notes/statistics/"),
        ("notes:detail", [5], "/notes/5/"),
        ("notes:edit", [5], "/notes/5/edit/"),
        ("notes:archive", [5], "/notes/5/archive/"),
        ("notes:delete", [5], "/notes/5/delete/"),
    ],
)
def test_reverse(name, args, url):
    assert reverse(name, args=args) == url


@pytest.mark.parametrize(
    "url, view",
    [
        ("/notes/", views.NoteListView),
        ("/notes/create/", views.NoteCreateView),
        ("/notes/statistics/", views.StatisticsView),
        ("/notes/5/", views.NoteDetailView),
        ("/notes/5/edit/", views.NoteUpdateView),
        ("/notes/5/delete/", views.NoteDeleteView),
    ],
)
def test_resolve_class_based(url, view):
    assert resolve(url).func.view_class is view


def test_archive_is_function_view():
    match = resolve("/notes/5/archive/")
    assert match.func is views.note_archive
    assert match.kwargs == {"note_id": 5}


def test_note_id_must_be_number():
    from django.urls import Resolver404

    with pytest.raises(Resolver404):
        resolve("/notes/abc/")
