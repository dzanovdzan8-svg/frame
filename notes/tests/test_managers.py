"""Методы NoteQuerySet (менеджер Note.objects)."""
from datetime import date, timedelta

import pytest

from notes.models import Note

NOTE_DAY = date(2027, 6, 3)


@pytest.fixture
def three_notes(note, draft_note, archived_note):
    """Активная заметка, черновик и архивная заметка одного автора."""
    return {"active": note, "draft": draft_note, "archived": archived_note}


def test_status_methods(three_notes):
    """active(), drafts() и archived() возвращают только свой статус."""
    assert list(Note.objects.active()) == [three_notes["active"]]
    assert list(Note.objects.drafts()) == [three_notes["draft"]]
    assert list(Note.objects.archived()) == [three_notes["archived"]]


@pytest.mark.parametrize(
    "method, status",
    [
        ("active", Note.Status.ACTIVE),
        ("drafts", Note.Status.DRAFT),
        ("archived", Note.Status.ARCHIVED),
    ],
)
def test_filter_by_status(three_notes, method, status):
    """Отдельная проверка для каждого метода и статуса."""
    notes = getattr(Note.objects, method)()
    assert notes.count() == 1
    assert {item.status for item in notes} == {status}


def test_on_date_returns_notes_for_selected_day(note):
    assert note in Note.objects.on_date(note.note_date)


def test_on_date_excludes_other_days(note):
    other_day = note.note_date + timedelta(days=1)
    assert note not in Note.objects.on_date(other_day)


def test_active_note_occupies_day(note):
    """Цепочка методов: активные заметки поездки на дату."""
    busy = Note.objects.active().on_date(NOTE_DAY).filter(trip=note.trip)
    assert busy.exists()
    assert Note.objects.blocking(note.trip, NOTE_DAY).exists()


@pytest.mark.parametrize("fixture_name", ["draft_note", "archived_note"])
def test_inactive_note_does_not_occupy_day(request, fixture_name):
    """Черновик и архивная заметка не занимают день поездки."""
    inactive = request.getfixturevalue(fixture_name)
    assert not Note.objects.blocking(inactive.trip, NOTE_DAY).exists()


def test_blocking_excludes_checked_note(note):
    """При редактировании заметка не конфликтует сама с собой."""
    assert not Note.objects.blocking(
        note.trip, NOTE_DAY, exclude_pk=note.pk
    ).exists()


def test_blocking_is_limited_to_trip(note, another_trip):
    assert not Note.objects.blocking(another_trip, NOTE_DAY).exists()


def test_visible_to_and_owned_by(note, another_note, user, another_user,
                                 moderator):
    assert list(Note.objects.visible_to(user)) == [note]
    assert list(Note.objects.owned_by(another_user)) == [another_note]
    # модератор видит все заметки, но изменять может только свои
    assert Note.objects.visible_to(moderator).count() == 2
    assert not Note.objects.owned_by(moderator).exists()


def test_guest_sees_nothing(note):
    from django.contrib.auth.models import AnonymousUser

    guest = AnonymousUser()
    assert not Note.objects.visible_to(guest).exists()
    assert not Note.objects.owned_by(guest).exists()


def test_with_related_uses_one_query(travel_data,
                                     django_assert_num_queries):
    """Поездка и автор приходят одним запросом (JOIN)."""
    with django_assert_num_queries(1):
        pairs = [
            (item.trip.title, item.traveler.name)
            for item in Note.objects.with_related()
        ]
    assert len(pairs) == 7


def test_fixture_data_counts(travel_data):
    assert Note.objects.active().count() == 6
    assert Note.objects.archived().count() == 1
    assert Note.objects.drafts().count() == 0
