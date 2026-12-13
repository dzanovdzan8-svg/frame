"""Модель Note: создание, связи, статусы и ограничение занятости дня."""
from datetime import date
from io import StringIO

import pytest
from django.core.management import call_command
from django.db import IntegrityError

from notes.models import Note
from travelers.models import Traveler
from trips.models import Trip

NOTE_DAY = date(2027, 6, 3)


def test_note_creation(note):
    """Заметка сохранена и получила первичный ключ."""
    assert note.pk is not None
    assert note.note_date == NOTE_DAY
    assert note.status == Note.Status.ACTIVE
    assert note.traveler.username == "olga"
    assert note.trip.title == "Карелия на байдарках"


def test_note_relations(note, user, trip):
    """Связи с автором и поездкой, обратные связи notes."""
    assert note.traveler == user
    assert note.trip == trip
    assert list(user.notes.all()) == [note]
    assert list(trip.notes.all()) == [note]


def test_note_str(note):
    assert str(note) == f"Заметка №{note.pk} (2027-06-03)"


def test_default_status_is_active(trip, user):
    note = Note.objects.create(trip=trip, traveler=user, note_date=NOTE_DAY)
    assert note.status == Note.Status.ACTIVE
    assert note.is_active


@pytest.mark.parametrize(
    "status, is_active",
    [("active", True), ("draft", False), ("archived", False)],
)
def test_is_active_property(trip, user, make_note, status, is_active):
    assert make_note(trip, user, status).is_active is is_active


def test_archive_changes_only_status(note):
    note.archive()
    note.refresh_from_db()
    assert note.status == Note.Status.ARCHIVED
    assert note.text == "Прошли первые порог и озеро"


def test_second_active_note_on_same_day_is_rejected(note, another_user):
    """UniqueConstraint: на день поездки - одна активная заметка."""
    with pytest.raises(IntegrityError):
        Note.objects.create(
            trip=note.trip, traveler=another_user, note_date=NOTE_DAY
        )


def test_draft_and_archived_do_not_block_day(note, draft_note,
                                             archived_note):
    """Черновик и архивная заметка сосуществуют с активной."""
    assert Note.objects.filter(note_date=NOTE_DAY).count() == 3


def test_archived_note_frees_day(note, another_user):
    note.archive()
    Note.objects.create(
        trip=note.trip, traveler=another_user, note_date=NOTE_DAY
    )
    assert Note.objects.active().on_date(NOTE_DAY).count() == 1


def test_crud(trip, user):
    note = Note.objects.create(
        trip=trip, traveler=user, note_date=NOTE_DAY, text="Первый день"
    )
    note.text = "Изменённый текст"
    note.save()
    assert Note.objects.get(pk=note.pk).text == "Изменённый текст"
    note.delete()
    assert not Note.objects.filter(pk=note.pk).exists()


def test_trip_delete_cascades_to_notes(note):
    note.trip.delete()
    assert not Note.objects.exists()


def test_author_with_notes_cannot_be_deleted(note):
    from django.db.models import ProtectedError

    with pytest.raises(ProtectedError):
        note.traveler.delete()


def test_fixture_data_relations(travel_data):
    note = Note.objects.select_related("trip", "traveler").get(pk=1)
    assert note.trip.title == "Байкал: неделя на берегу"
    assert note.traveler.name == "Анна Смирнова"
    assert note.traveler.notes.count() == 4


def test_load_pr7_data_is_repeatable(db):
    """Команда переноса данных ПР7 при повторном запуске ничего
    не дублирует."""
    call_command("load_pr7_data", stdout=StringIO())
    call_command("load_pr7_data", stdout=StringIO())
    assert Trip.objects.count() == 3
    assert Traveler.objects.count() == 2
    assert Note.objects.count() == 7
    assert Note.objects.get(pk=6).trip_id == 3
    assert Note.objects.get(pk=7).status == Note.Status.ARCHIVED
