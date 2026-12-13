"""Формы заметок: NoteForm (бизнес-правила) и NoteFilterForm."""
import pytest

from notes.forms import NoteFilterForm, NoteForm


@pytest.fixture
def note_data(trip):
    """Корректные данные новой заметки на свободный день поездки."""
    return {
        "trip": trip.pk,
        "note_date": "2027-06-05",
        "text": "Тропа вдоль берега",
        "status": "active",
    }


def test_valid_form(note_data):
    form = NoteForm(note_data)
    assert form.is_valid(), form.errors
    # пробелы по краям текста убираются
    assert NoteForm({**note_data, "text": "  Тропа  "}).is_valid()


def test_author_is_not_a_form_field(note_data):
    assert "traveler" not in NoteForm(note_data).fields


@pytest.mark.parametrize("day", ["2027-05-31", "2027-06-08"])
def test_date_outside_trip_is_rejected(note_data, day):
    """Дата должна входить в период поездки (аналог запрета
    бронирования на недопустимую дату)."""
    form = NoteForm({**note_data, "note_date": day})
    assert not form.is_valid()
    assert "проходит с 01.06.2027 по 07.06.2027" in (
        form.errors["note_date"][0]
    )


def test_busy_day_is_rejected_once(note, note_data):
    """Второй активной заметки на занятый день быть не может;
    сообщение показывается один раз."""
    form = NoteForm({**note_data, "note_date": "2027-06-03"})
    assert not form.is_valid()
    assert len(form.non_field_errors()) == 1
    assert "уже есть активная заметка" in form.non_field_errors()[0]


def test_draft_on_busy_day_is_allowed(note, note_data):
    form = NoteForm({**note_data, "note_date": "2027-06-03",
                     "status": "draft"})
    assert form.is_valid(), form.errors


@pytest.mark.parametrize("fixture_name", ["draft_note", "archived_note"])
def test_day_with_inactive_note_is_free(request, note_data, fixture_name):
    """Черновик или архивная заметка не мешают новой активной."""
    request.getfixturevalue(fixture_name)
    form = NoteForm({**note_data, "note_date": "2027-06-03"})
    assert form.is_valid(), form.errors


def test_edit_does_not_conflict_with_itself(note, note_data):
    form = NoteForm(
        {**note_data, "note_date": "2027-06-03",
         "text": "Новый текст заметки"},
        instance=note,
    )
    assert form.is_valid(), form.errors


def test_edit_cannot_move_to_busy_day(note, another_note, note_data):
    form = NoteForm({**note_data, "note_date": "2027-06-04"},
                    instance=note)
    assert not form.is_valid()
    assert "уже есть активная заметка" in form.non_field_errors()[0]


def test_short_text_and_missing_fields(db):
    form = NoteForm({"text": "ок"})
    assert not form.is_valid()
    for field in ("trip", "note_date", "text"):
        assert field in form.errors
    assert "не меньше 5 символов" in form.errors["text"][0]


# --- фильтр списка заметок ---------------------------------------------

def test_filter_form_period_check(db):
    form = NoteFilterForm({"date_from": "2027-08-01",
                           "date_to": "2027-07-01"})
    assert not form.is_valid()
    assert "не может быть позже" in form.non_field_errors()[0]


def test_filter_form_strips_query(db):
    form = NoteFilterForm({"q": "  байкал  "})
    assert form.is_valid()
    assert form.cleaned_data["q"] == "байкал"


@pytest.mark.parametrize(
    "can_view_all, has_author", [(False, False), (True, True)]
)
def test_author_filter_only_for_moderator(db, can_view_all, has_author):
    form = NoteFilterForm(can_view_all=can_view_all)
    assert ("traveler" in form.fields) is has_author
    sorts = [value for value, _ in form.fields["sort"].choices]
    assert ("author" in sorts) is has_author
