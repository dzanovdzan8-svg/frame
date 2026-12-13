"""Административный интерфейс заметок и поездок."""
from datetime import date

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from pytest_django.asserts import assertContains, assertNotContains

from notes.models import Note


@pytest.fixture
def admin_with_data(travel_data, admin_client):
    """admin_client - встроенная фикстура pytest-django (суперпользователь).
    Данные загружаются раньше: фикстура задаёт пользователям pk 1 и 2."""
    return admin_client


@pytest.mark.parametrize(
    "url",
    ["/admin/", "/admin/trips/trip/", "/admin/travelers/traveler/",
     "/admin/notes/note/", "/admin/auth/group/"],
)
def test_admin_pages_open(admin_with_data, url):
    assert admin_with_data.get(url).status_code == 200


def test_admin_search_and_filter(admin_with_data):
    response = admin_with_data.get("/admin/notes/note/", {"q": "Байкале"})
    assertContains(response, "Ледяная вода")
    response = admin_with_data.get(
        "/admin/notes/note/", {"status__exact": "archived"}
    )
    assertContains(response, "Черновик, заменён")
    assertNotContains(response, "Ледяная вода")


def test_trip_card_shows_inline_notes(admin_with_data):
    response = admin_with_data.get("/admin/trips/trip/1/change/")
    assertContains(response, "Дошли до мыса Бурхан")


def test_note_list_has_no_n_plus_one(admin_with_data):
    """Число запросов не растёт вместе с числом заметок."""
    with CaptureQueriesContext(connection) as before:
        admin_with_data.get("/admin/notes/note/")
    for day in range(4, 9):
        Note.objects.create(
            trip_id=3, traveler_id=2, note_date=date(2026, 5, day)
        )
    with CaptureQueriesContext(connection) as after:
        admin_with_data.get("/admin/notes/note/")
    assert len(before) == len(after)


def test_make_active_action_respects_busy_day(admin_with_data):
    admin_with_data.post(
        "/admin/notes/note/",
        {"action": "make_active", "_selected_action": ["7"]},
    )
    # день 2026-05-03 занят заметкой №6, поэтому №7 остаётся в архиве
    assert Note.objects.get(pk=7).status == Note.Status.ARCHIVED


def test_traveler_admin_pages(admin_with_data):
    response = admin_with_data.get("/admin/travelers/traveler/")
    assertContains(response, "Анна Смирнова")
    assertContains(response, "Всего заметок")
    response = admin_with_data.get("/admin/travelers/traveler/add/")
    assertContains(response, 'name="password1"')
    assertContains(response, 'name="name"')
    response = admin_with_data.get("/admin/travelers/traveler/1/change/")
    assertContains(response, "Дошли до мыса Бурхан")
