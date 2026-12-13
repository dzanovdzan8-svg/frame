"""Модель Trip: поля, slug, вычисляемая длительность, связи."""
from datetime import date

import pytest
from django.db import IntegrityError

from notes.models import Note
from trips.models import Trip


def test_trip_creation(trip):
    """Поездка сохранена, поля совпадают с переданными значениями."""
    assert trip.pk is not None
    assert trip.title == "Карелия на байдарках"
    assert trip.country == "Россия"
    assert trip.start_date == date(2027, 6, 1)
    assert trip.end_date == date(2027, 6, 7)


def test_trip_str(trip):
    assert str(trip) == "Карелия на байдарках"


def test_slug_and_absolute_url(trip):
    assert trip.slug == "kareliya-na-baidarkah"
    assert trip.get_absolute_url() == "/trips/kareliya-na-baidarkah/"


def test_duration_is_calculated_by_database(trip):
    trip.refresh_from_db()
    # оба дня включительно: с 1 по 7 июня
    assert trip.duration_days == 7


def test_same_title_gets_unique_slug(trip):
    twin = Trip.objects.create(
        title="Карелия на байдарках",
        country="Россия",
        start_date=date(2028, 6, 1),
        end_date=date(2028, 6, 3),
    )
    assert twin.slug == "kareliya-na-baidarkah-2"


@pytest.mark.parametrize(
    "day, expected",
    [
        (date(2027, 6, 1), True),   # первый день
        (date(2027, 6, 7), True),   # последний день
        (date(2027, 5, 31), False),  # накануне
        (date(2027, 6, 8), False),  # на следующий день после окончания
    ],
)
def test_includes_day(trip, day, expected):
    assert trip.includes_day(day) is expected


def test_trip_and_note_relation(trip, user):
    """Заметка связана с поездкой, поездка видит заметку через notes."""
    note = Note.objects.create(
        trip=trip, traveler=user, note_date=date(2027, 6, 2), text="День 2"
    )
    assert note.trip == trip
    assert list(trip.notes.all()) == [note]


def test_end_date_before_start_is_rejected(db):
    with pytest.raises(IntegrityError):
        Trip.objects.create(
            title="Ошибка в датах",
            country="Россия",
            start_date=date(2027, 7, 10),
            end_date=date(2027, 7, 1),
        )


def test_fixture_data_trips(travel_data):
    """Данные учебной фикстуры загружаются полностью."""
    baikal = Trip.objects.get(pk=1)
    assert baikal.slug == "baikal-nedelya-na-beregu"
    assert baikal.duration_days == 8
    assert baikal.notes.count() == 3
