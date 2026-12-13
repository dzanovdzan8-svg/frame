"""Страницы поездок: список, карточка, свободные поездки, формы."""
from datetime import date

import pytest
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

from trips import views
from trips.models import Trip

BAIKAL_URL = "/trips/baikal-nedelya-na-beregu/"


# --- список поездок ---------------------------------------------------

def test_trip_list_opens(client, trip):
    response = client.get(reverse("trips:list"))
    assert response.status_code == 200
    assertTemplateUsed(response, "trips/trip_list.html")
    assertTemplateUsed(response, "trips/includes/trip_card.html")
    assert list(response.context["trips"]) == [trip]
    assertContains(response, f'href="{trip.get_absolute_url()}"')


def test_trip_list_reads_database(client, trip):
    Trip.objects.filter(pk=trip.pk).update(title="Новое имя")
    response = client.get("/trips/")
    assertContains(response, "Новое имя")
    assertNotContains(response, "Карелия")


@pytest.mark.parametrize(
    "params, count",
    [
        ({}, 3),
        ({"country": "Турция"}, 1),
        ({"min_days": 9}, 1),
        ({"q": "байкал"}, 1),  # поиск без учёта регистра кириллицы
        ({"q": "турция"}, 1),
        ({"country": "Нигерия"}, 0),
        ({"sort": "id; DROP", "min_days": "abc"}, 3),  # мусор игнорируется
    ],
)
def test_trip_list_filters(client, travel_data, params, count):
    response = client.get("/trips/", params)
    assert len(response.context["trips"]) == count
    assertContains(response, f"Всего поездок: {count}")


def test_trip_list_sorting(client, travel_data):
    response = client.get("/trips/", {"sort": "-duration"})
    assert response.context["trips"][0].title == "Золотое кольцо"
    response = client.get("/trips/", {"sort": "title"})
    assert response.context["trips"][0].title == "Байкал: неделя на берегу"
    response = client.get("/trips/", {"sort": "id; DROP"})
    assert response.context["sort"] == "start"


def test_empty_trip_list(client, db):
    response = client.get("/trips/")
    assertContains(response, "Поездки не найдены.")


def test_trip_list_queries(client, travel_data, django_assert_num_queries):
    """Число запросов не зависит от числа поездок:
    навигация, список с подсчётом заметок, список стран."""
    with django_assert_num_queries(3):
        client.get("/trips/")


# --- карточка поездки --------------------------------------------------

def test_trip_detail_for_owner(client, anna):
    # Анна видит ссылки на свои 2 заметки, день Ивана - без текста
    client.force_login(anna)
    response = client.get(BAIKAL_URL)
    assert response.status_code == 200
    assertTemplateUsed(response, "trips/trip_detail.html")
    assertContains(response, "Мои заметки поездки")
    assert len(response.context["trip_notes"]) == 2
    assert list(response.context["other_busy_days"]) == [date(2026, 7, 13)]


def test_trip_detail_for_guest(client, travel_data):
    response = client.get(BAIKAL_URL)
    assert len(response.context["trip_notes"]) == 0
    assertContains(response, "Войдите, чтобы добавить заметку")
    assertNotContains(response, "Изменить поездку")


def test_trip_detail_queries(client, travel_data, django_assert_num_queries):
    # навигация, поездка, заметки с авторами (JOIN), заметка на сегодня
    with django_assert_num_queries(4):
        client.get(BAIKAL_URL)


def test_missing_trip_returns_404(client, db):
    response = client.get("/trips/net-takoi-poezdki/")
    assert response.status_code == 404


# --- поездки без заметки на дату ---------------------------------------

def test_available_page_without_date(client, db):
    response = client.get("/trips/available/")
    assert response.status_code == 200
    assertTemplateUsed(response, "trips/available.html")


def test_free_day_is_available(client, note):
    response = client.get("/trips/available/", {"date": "2027-06-05"})
    assertContains(response, "Карелия")


def test_busy_day_is_not_available(client, note):
    response = client.get("/trips/available/", {"date": "2027-06-03"})
    assertNotContains(response, "Карелия")
    assertContains(response, "нет поездок")


def test_archived_note_frees_the_day(client, note):
    note.archive()
    response = client.get("/trips/available/", {"date": "2027-06-03"})
    assertContains(response, "Карелия")


@pytest.mark.parametrize(
    "value", ["не дата", "2026-07-12' OR '1'='1"], ids=["text", "sql"]
)
def test_invalid_date_is_safe(client, trip, value):
    response = client.get("/trips/available/", {"date": value})
    assert response.status_code == 200
    assertContains(response, "Неверный формат даты.")
    assert Trip.objects.count() == 1


# --- создание и изменение (организатор поездок) ------------------------

@pytest.fixture
def organizer_client(client, organizer, settings, tmp_path):
    # загруженные фотографии сохраняются во временный каталог
    settings.MEDIA_ROOT = tmp_path
    client.force_login(organizer)
    return client


def test_create_form_uses_multipart_and_csrf(organizer_client):
    response = organizer_client.get("/trips/create/")
    assertContains(response, 'enctype="multipart/form-data"')
    assertContains(response, "csrfmiddlewaretoken")


def test_create_trip_with_image(organizer_client, png_file):
    response = organizer_client.post("/trips/create/", {
        "title": "  Карелия   на байдарках ",
        "country": "Россия",
        "start_date": "2027-06-01",
        "end_date": "2027-06-07",
        "image": png_file,
    })
    trip = Trip.objects.get(slug="kareliya-na-baidarkah")
    assertRedirects(response, trip.get_absolute_url())
    assert trip.title == "Карелия на байдарках"
    assert trip.image.name.startswith("trips/")
    assertContains(organizer_client.get(trip.get_absolute_url()),
                   trip.image.url)


def test_invalid_trip_is_not_saved(organizer_client):
    response = organizer_client.post("/trips/create/", {
        "title": "X", "country": "Y",
        "start_date": "2027-06-07", "end_date": "2027-06-01",
    })
    assert response.status_code == 200
    assertContains(response, "не может быть раньше начала")
    assert Trip.objects.count() == 0


def test_edit_trip(organizer_client, trip):
    url = reverse("trips:edit", args=[trip.slug])
    response = organizer_client.post(url, {
        "title": trip.title, "country": trip.country,
        "start_date": "2027-06-01", "end_date": "2027-06-10",
    })
    assertRedirects(response, trip.get_absolute_url())
    trip.refresh_from_db()
    assert trip.duration_days == 10
    assert Trip.objects.count() == 1


def test_edit_cannot_leave_notes_outside_period(organizer_client, note):
    url = reverse("trips:edit", args=[note.trip.slug])
    response = organizer_client.post(url, {
        "title": note.trip.title, "country": note.trip.country,
        "start_date": "2027-06-05", "end_date": "2027-06-07",
    })
    assertContains(response, "Заметок вне нового периода: 1")


def test_edit_missing_trip_is_404(organizer_client):
    assert organizer_client.get("/trips/net-takoi/edit/").status_code == 404


def test_page_titles(organizer_client, trip):
    response = organizer_client.get(trip.get_absolute_url())
    assertContains(
        response, "<title>Карелия на байдарках – Путевые заметки</title>"
    )
    response = organizer_client.get(f"{trip.get_absolute_url()}edit/")
    assertContains(
        response,
        "<title>Изменение поездки «Карелия на байдарках» – "
        "Путевые заметки</title>",
    )


@pytest.mark.parametrize(
    "view, base",
    [
        (views.TripListView, ListView),
        (views.TripDetailView, DetailView),
        (views.AvailableTripsView, TemplateView),
        (views.TripCreateView, CreateView),
        (views.TripUpdateView, UpdateView),
    ],
)
def test_views_are_class_based(view, base):
    assert issubclass(view, base)
