"""Формы поездок: TripForm и AvailableDateForm."""
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from trips.forms import MAX_IMAGE_SIZE, AvailableDateForm, TripForm


@pytest.fixture
def trip_data():
    return {
        "title": "  Карелия   на байдарках ",
        "country": "Россия",
        "start_date": "2027-06-01",
        "end_date": "2027-06-07",
    }


def test_valid_form_normalizes_title(db, trip_data):
    form = TripForm(trip_data)
    assert form.is_valid(), form.errors
    assert form.cleaned_data["title"] == "Карелия на байдарках"


def test_end_before_start_is_error(db, trip_data):
    trip_data["end_date"] = "2027-05-30"
    form = TripForm(trip_data)
    assert not form.is_valid()
    assert "не может быть раньше начала" in form.errors["end_date"][0]


@pytest.mark.parametrize("field", ["title", "country", "start_date"])
def test_required_fields(db, trip_data, field):
    trip_data[field] = ""
    form = TripForm(trip_data)
    assert not form.is_valid()
    assert field in form.errors


def test_image_is_accepted(db, trip_data, png_file):
    form = TripForm(trip_data, {"image": png_file})
    assert form.is_valid(), form.errors


def test_not_an_image_is_rejected(db, trip_data):
    fake = SimpleUploadedFile("photo.png", b"not an image", "image/png")
    form = TripForm(trip_data, {"image": fake})
    assert not form.is_valid()
    assert "image" in form.errors


def test_too_large_image_is_rejected(db, trip_data, png_file,
                                     monkeypatch):
    monkeypatch.setattr(png_file, "size", MAX_IMAGE_SIZE + 1)
    form = TripForm(trip_data, {"image": png_file})
    assert not form.is_valid()
    assert form.errors["image"] == ["Файл больше 2 МБ."]


def test_edit_cannot_leave_notes_outside_period(trip, user, make_note):
    make_note(trip, user, "active")  # заметка на 3 июня
    form = TripForm(
        {
            "title": trip.title,
            "country": trip.country,
            "start_date": "2027-06-04",
            "end_date": "2027-06-07",
        },
        instance=trip,
    )
    assert not form.is_valid()
    assert "Заметок вне нового периода: 1" in form.non_field_errors()[0]


@pytest.mark.parametrize(
    "value, valid",
    [("2027-06-03", True), ("", False), ("не дата", False)],
    ids=["date", "empty", "text"],
)
def test_available_date_form(value, valid):
    assert AvailableDateForm({"date": value}).is_valid() is valid
