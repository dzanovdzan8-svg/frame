"""Страницы заметок: список, карточка, создание, изменение, архив,
удаление. Запросы выполняются от имени автора заметок."""
from datetime import date

import pytest
from django.test import Client
from django.urls import reverse
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)
from pytest_django.asserts import (
    assertContains,
    assertNotContains,
    assertRedirects,
    assertTemplateUsed,
)

from homepage.views import IndexView
from notes import views
from notes.models import Note
from travelnotes.utils import DataMixin


def note_ids(response):
    """id заметок текущей страницы списка (контекст notes)."""
    return [item["id"] for item in response.context["notes"]]


# --- список ------------------------------------------------------------

def test_list_opens_for_author(auth_client, note):
    response = auth_client.get(reverse("notes:list"))
    assert response.status_code == 200
    assertTemplateUsed(response, "notes/note_list.html")
    assertTemplateUsed(response, "notes/includes/note_status.html")
    assert "notes" in response.context
    assert note_ids(response) == [note.pk]


def test_list_contains_only_own_notes(auth_client, user, another_user,
                                      trip, make_note):
    """Две заметки пользователя и одна чужая: в списке только свои."""
    first = make_note(trip, user, "active", date(2027, 6, 1))
    second = make_note(trip, user, "active", date(2027, 6, 2))
    foreign = make_note(trip, another_user, "active", date(2027, 6, 3))
    response = auth_client.get(reverse("notes:list"))
    assert response.status_code == 200
    ids = note_ids(response)
    assert ids == [first.pk, second.pk]
    assert foreign.pk not in ids
    assert response.context["total"] == 2
    assertContains(response, "Мои заметки")


@pytest.mark.parametrize(
    "status, expected",
    [("active", 1), ("draft", 1), ("archived", 1), ("all", 3),
     ("'; DROP", 1)],
)
def test_status_filter(auth_client, note, draft_note, archived_note,
                       status, expected):
    """Неизвестный статус заменяется значением по умолчанию."""
    response = auth_client.get("/notes/", {"status": status})
    assert response.context["total"] == expected


def test_wrong_filter_values_do_not_break_page(auth_client, note):
    response = auth_client.get(
        "/notes/", {"trip": "abc", "date_from": "31-31-2026"}
    )
    assert response.status_code == 200
    assertContains(response, "Фильтр содержит ошибки")
    assert response.context["form"].has_error("date_from")
    assert response.context["form"].has_error("trip")
    assert response.context["total"] == 1


def test_search_by_text(auth_client, note, draft_note):
    response = auth_client.get("/notes/", {"q": "порог", "status": "all"})
    assert note_ids(response) == [note.pk]


def test_empty_list(auth_client):
    response = auth_client.get("/notes/")
    assertContains(response, "Заметки не найдены.")


def test_pagination(auth_client, user, trip, make_note):
    for day in range(1, 8):
        make_note(trip, user, "active", date(2027, 6, day))
    response = auth_client.get("/notes/", {"sort": "-date"})
    assert response.context["is_paginated"]
    assert len(response.context["notes"]) == 5
    assertContains(response, "?sort=-date&amp;page=2")
    response = auth_client.get("/notes/", {"sort": "-date", "page": 2})
    assert len(response.context["notes"]) == 2


@pytest.mark.parametrize("page", ["x", "99"])
def test_wrong_page_number_returns_404(auth_client, note, page):
    assert auth_client.get("/notes/", {"page": page}).status_code == 404


# --- карточка ----------------------------------------------------------

def test_detail_of_own_note(auth_client, note):
    response = auth_client.get(reverse("notes:detail", args=[note.pk]))
    assert response.status_code == 200
    assertTemplateUsed(response, "notes/note_detail.html")
    assert response.context["note"] == note
    # данные связанной поездки и автора
    assertContains(response, "Карелия на байдарках")
    assertContains(response, "Ольга Ветрова")
    assertContains(response, "Активна")
    assertContains(response, f'href="/notes/{note.pk}/edit/"')


def test_detail_of_missing_note_is_404(auth_client, db):
    response = auth_client.get(reverse("notes:detail", args=[9999]))
    assert response.status_code == 404


# --- создание ----------------------------------------------------------

def test_create_form_with_initial_values(auth_client, trip):
    response = auth_client.get(
        "/notes/create/", {"trip": trip.pk, "date": "2027-06-05"}
    )
    assert response.status_code == 200
    assertTemplateUsed(response, "notes/note_form.html")
    assertContains(response, "csrfmiddlewaretoken")
    assert response.context["form"].initial["trip"] == trip.pk
    assert response.context["form"].initial["note_date"] == date(2027, 6, 5)


def test_create_sets_author_from_request(auth_client, user, another_user,
                                         trip):
    """Автор - текущий пользователь, подставить чужой id нельзя."""
    response = auth_client.post("/notes/create/", {
        "trip": trip.pk, "traveler": another_user.pk,
        "note_date": "2027-06-05", "text": "Тропа вдоль берега",
        "status": "active",
    })
    created = Note.objects.get()
    assertRedirects(response, f"/notes/{created.pk}/")
    assert created.traveler == user
    assert created.text == "Тропа вдоль берега"


def test_create_on_busy_day_is_not_saved(auth_client, note):
    response = auth_client.post("/notes/create/", {
        "trip": note.trip.pk, "note_date": "2027-06-03",
        "text": "Ещё одна", "status": "active",
    })
    assert response.status_code == 200
    assertContains(response, "уже есть активная заметка")
    assert Note.objects.count() == 1


# --- изменение ---------------------------------------------------------

def test_edit_own_note_changes_existing_object(auth_client, note, user,
                                               another_trip):
    """Меняются дата и поездка; автор и число записей прежние."""
    response = auth_client.post(f"/notes/{note.pk}/edit/", {
        "trip": another_trip.pk, "note_date": "2027-08-14",
        "text": "Перенесено в другую поездку", "status": "active",
    })
    assertRedirects(response, f"/notes/{note.pk}/")
    note.refresh_from_db()
    assert note.trip == another_trip
    assert note.note_date == date(2027, 8, 14)
    assert note.traveler == user
    assert Note.objects.count() == 1


def test_edit_keeps_errors_and_entered_data(auth_client, note,
                                            another_note):
    response = auth_client.post(f"/notes/{note.pk}/edit/", {
        "trip": note.trip.pk, "note_date": "2027-06-04",
        "text": "Пытаюсь занять чужой день", "status": "active",
    })
    assert response.status_code == 200
    assertContains(response, "уже есть активная заметка")
    assertContains(response, "Пытаюсь занять чужой день")
    note.refresh_from_db()
    assert note.note_date == date(2027, 6, 3)


# --- архив: только POST ------------------------------------------------

def test_archive_by_post(auth_client, note):
    response = auth_client.post(f"/notes/{note.pk}/archive/", follow=True)
    assertContains(response, "перенесена в архив")
    note.refresh_from_db()
    assert note.status == Note.Status.ARCHIVED


def test_archive_by_get_is_not_allowed(auth_client, note):
    response = auth_client.get(f"/notes/{note.pk}/archive/")
    assert response.status_code == 405
    note.refresh_from_db()
    assert note.status == Note.Status.ACTIVE


def test_archive_of_archived_note_changes_nothing(auth_client,
                                                  archived_note):
    response = auth_client.post(
        f"/notes/{archived_note.pk}/archive/", follow=True
    )
    assert response.status_code == 200
    assertContains(response, "Заметка уже в архиве.")
    archived_note.refresh_from_db()
    assert archived_note.status == Note.Status.ARCHIVED


def test_archive_needs_csrf_token(user, note):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    response = client.post(f"/notes/{note.pk}/archive/")
    assert response.status_code == 403
    note.refresh_from_db()
    assert note.status == Note.Status.ACTIVE


# --- удаление ----------------------------------------------------------

def test_delete_with_confirmation(auth_client, note):
    response = auth_client.get(f"/notes/{note.pk}/delete/")
    assertContains(response, f"Удалить заметку №{note.pk}?")
    response = auth_client.post(f"/notes/{note.pk}/delete/")
    assertRedirects(response, reverse("notes:list"))
    assert not Note.objects.exists()


@pytest.mark.parametrize("url", ["/notes/999/edit/", "/notes/999/delete/"])
def test_missing_note_pages_return_404(auth_client, url):
    assert auth_client.get(url).status_code == 404


# --- классовые представления и заголовки (ПР13) ------------------------

@pytest.mark.parametrize(
    "view, base",
    [
        (IndexView, TemplateView),
        (views.NoteListView, ListView),
        (views.NoteDetailView, DetailView),
        (views.NoteCreateView, CreateView),
        (views.NoteUpdateView, UpdateView),
        (views.StatisticsView, TemplateView),
    ],
)
def test_views_use_data_mixin(view, base):
    assert issubclass(view, base)
    assert issubclass(view, DataMixin)
    # примесь стоит раньше базового класса Django
    assert view.__mro__.index(DataMixin) < view.__mro__.index(base)


def test_page_titles(auth_client, note):
    pages = {
        "/notes/": "Заметки",
        f"/notes/{note.pk}/": f"Заметка №{note.pk}",
        "/notes/create/": "Новая заметка",
        f"/notes/{note.pk}/edit/": f"Изменение заметки №{note.pk}",
        "/notes/statistics/": "Статистика",
    }
    for url, title in pages.items():
        assertContains(
            auth_client.get(url),
            f"<title>{title} – Путевые заметки</title>",
        )


def test_moderator_list_with_all_authors(client, travel_data, moderator):
    """Модератор видит заметки всех авторов и фильтр по автору."""
    client.force_login(moderator)
    response = client.get("/notes/", {"status": "all"})
    assert response.context["total"] == 7
    assert response.context["paginator"].num_pages == 2
    assert response.context["active_count"] == 6
    assertContains(response, "Заметки всех путешественников")
    response = client.get("/notes/", {"trip": 1, "traveler": 1})
    assert response.context["total"] == 2
    assertNotContains(response, "Черновик, заменён")
