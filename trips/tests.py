import shutil
import tempfile
from datetime import date
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings
from PIL import Image

from notes.models import Note
from travelnotes.testing import fixture_user, make_organizer

from .models import Trip

BAIKAL_URL = "/trips/baikal-nedelya-na-beregu/"


class TripModelTests(TestCase):
    fixtures = ["travelnotes"]

    def test_duration_and_str(self):
        trip = Trip.objects.get(pk=1)
        self.assertEqual(str(trip), "Байкал: неделя на берегу")
        self.assertEqual(trip.duration_days, 8)
        self.assertTrue(trip.includes_day(date(2026, 7, 12)))
        self.assertFalse(trip.includes_day(date(2026, 7, 20)))

    def test_slug_and_absolute_url(self):
        trip = Trip.objects.get(pk=1)
        self.assertEqual(trip.slug, "baikal-nedelya-na-beregu")
        self.assertEqual(trip.get_absolute_url(), BAIKAL_URL)

    def test_new_trip_gets_unique_slug_and_duration(self):
        trip = Trip.objects.create(
            title="Байкал: неделя на берегу",
            country="Россия",
            start_date=date(2027, 1, 1),
            end_date=date(2027, 1, 3),
        )
        trip.refresh_from_db()
        self.assertEqual(trip.slug, "baikal-nedelya-na-beregu-2")
        self.assertEqual(trip.duration_days, 3)

    def test_reverse_relation_notes(self):
        trip = Trip.objects.get(pk=1)
        self.assertEqual(trip.notes.count(), 3)

    def test_end_date_before_start_is_rejected(self):
        with self.assertRaises(IntegrityError):
            Trip.objects.create(
                title="X",
                country="Y",
                start_date=date(2026, 7, 10),
                end_date=date(2026, 7, 1),
            )


class TripPagesTests(TestCase):
    fixtures = ["travelnotes"]

    def test_trip_list_uses_templates_and_data(self):
        response = self.client.get("/trips/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "trips/trip_list.html")
        self.assertTemplateUsed(response, "trips/includes/trip_card.html")
        self.assertContains(response, "Всего поездок: 3")
        self.assertContains(response, f'href="{BAIKAL_URL}"')

    def test_trip_list_reads_database(self):
        Trip.objects.filter(pk=1).update(title="Новое имя")
        response = self.client.get("/trips/")
        self.assertContains(response, "Новое имя")
        self.assertNotContains(response, "Байкал")

    def test_filter_by_country(self):
        response = self.client.get("/trips/", {"country": "Турция"})
        self.assertContains(response, "Всего поездок: 1")
        self.assertContains(response, "Стамбул")

    def test_filter_by_min_days(self):
        response = self.client.get("/trips/", {"min_days": 9})
        self.assertContains(response, "Всего поездок: 1")
        self.assertContains(response, "Золотое кольцо")

    def test_search_is_case_insensitive_for_cyrillic(self):
        response = self.client.get("/trips/", {"q": "байкал"})
        self.assertContains(response, "Всего поездок: 1")
        response = self.client.get("/trips/", {"q": "турция"})
        self.assertContains(response, "Стамбул")

    def test_sorting(self):
        response = self.client.get("/trips/", {"sort": "-duration"})
        trips = list(response.context["trips"])
        self.assertEqual(trips[0].title, "Золотое кольцо")
        response = self.client.get("/trips/", {"sort": "title"})
        self.assertEqual(
            response.context["trips"][0].title, "Байкал: неделя на берегу"
        )

    def test_unknown_sort_and_wrong_min_days_are_ignored(self):
        response = self.client.get(
            "/trips/", {"sort": "id; DROP", "min_days": "abc"}
        )
        self.assertContains(response, "Всего поездок: 3")
        self.assertEqual(response.context["sort"], "start")

    def test_filter_without_results(self):
        response = self.client.get("/trips/", {"country": "Нигерия"})
        self.assertContains(response, "Поездки не найдены.")

    def test_trip_detail_with_notes(self):
        # Анна видит ссылки на свои 2 заметки, день Ивана - без текста
        self.client.force_login(fixture_user(1))
        response = self.client.get(BAIKAL_URL)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "trips/trip_detail.html")
        self.assertContains(response, "Мои заметки поездки")
        self.assertEqual(len(response.context["trip_notes"]), 2)
        self.assertContains(response, "Анна Смирнова")
        self.assertEqual(
            list(response.context["other_busy_days"]), [date(2026, 7, 13)]
        )

    def test_trip_detail_for_guest(self):
        response = self.client.get(BAIKAL_URL)
        self.assertEqual(len(response.context["trip_notes"]), 0)
        self.assertContains(response, "Войдите, чтобы добавить заметку")
        self.assertNotContains(response, "Изменить поездку")

    def test_missing_trip_returns_404(self):
        response = self.client.get("/trips/net-takoi-poezdki/")
        self.assertEqual(response.status_code, 404)

    def test_available_page_without_date(self):
        response = self.client.get("/trips/available/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "trips/available.html")

    def test_available_trip_on_free_day(self):
        response = self.client.get(
            "/trips/available/", {"date": "2026-07-15"}
        )
        self.assertContains(response, "Байкал")

    def test_busy_day_is_not_available(self):
        response = self.client.get(
            "/trips/available/", {"date": "2026-07-12"}
        )
        self.assertNotContains(response, "Байкал")
        self.assertContains(response, "нет поездок")

    def test_archived_note_frees_the_day(self):
        Note.objects.get(pk=1).archive()
        response = self.client.get(
            "/trips/available/", {"date": "2026-07-12"}
        )
        self.assertContains(response, "Байкал")

    def test_invalid_date_is_safe(self):
        for value in ("не дата", "2026-07-12' OR '1'='1"):
            response = self.client.get(
                "/trips/available/", {"date": value}
            )
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Неверный формат даты.")
        self.assertEqual(Trip.objects.count(), 3)


class TripQueriesTests(TestCase):
    """Количество SQL-запросов не зависит от числа поездок."""

    fixtures = ["travelnotes"]

    def test_trip_list_queries(self):
        # навигация (1) + список с подсчётом заметок (1) + страны (1)
        with self.assertNumQueries(3):
            self.client.get("/trips/")

    def test_trip_detail_queries(self):
        # навигация, поездка, заметки с авторами (JOIN), заметка на сегодня
        with self.assertNumQueries(4):
            self.client.get(BAIKAL_URL)


class EmptyTripsTests(TestCase):
    def test_empty_database_does_not_break_pages(self):
        response = self.client.get("/trips/")
        self.assertContains(response, "Поездки не найдены.")
        response = self.client.get("/trips/baikal/")
        self.assertEqual(response.status_code, 404)


def png_file(name="photo.png"):
    buffer = BytesIO()
    Image.new("RGB", (40, 30), (30, 120, 160)).save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), "image/png")


class TripFormViewsTests(TestCase):
    fixtures = ["travelnotes"]

    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)
        self.client.force_login(make_organizer())

    def test_create_trip_with_image(self):
        response = self.client.post("/trips/create/", {
            "title": "  Карелия   на байдарках ",
            "country": "Россия",
            "start_date": "2027-06-01",
            "end_date": "2027-06-07",
            "image": png_file(),
        })
        trip = Trip.objects.get(slug="kareliya-na-baidarkah")
        self.assertRedirects(response, trip.get_absolute_url())
        self.assertEqual(trip.title, "Карелия на байдарках")
        self.assertTrue(trip.image.name.startswith("trips/"))
        response = self.client.get(trip.get_absolute_url())
        self.assertContains(response, trip.image.url)

    def test_form_uses_multipart_and_csrf(self):
        response = self.client.get("/trips/create/")
        self.assertContains(response, 'enctype="multipart/form-data"')
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_end_before_start_is_error(self):
        response = self.client.post("/trips/create/", {
            "title": "X", "country": "Y",
            "start_date": "2027-06-07", "end_date": "2027-06-01",
        })
        self.assertContains(response, "не может быть раньше начала")
        self.assertEqual(Trip.objects.count(), 3)

    def test_not_an_image_is_rejected(self):
        fake = SimpleUploadedFile("photo.png", b"not an image", "image/png")
        response = self.client.post("/trips/create/", {
            "title": "X", "country": "Y",
            "start_date": "2027-06-01", "end_date": "2027-06-02",
            "image": fake,
        })
        self.assertTrue(response.context["form"].has_error("image"))

    def test_edit_cannot_leave_notes_outside_period(self):
        response = self.client.post(f"{BAIKAL_URL}edit/", {
            "title": "Байкал: неделя на берегу", "country": "Россия",
            "start_date": "2026-07-13", "end_date": "2026-07-17",
        })
        self.assertContains(response, "Заметок вне нового периода: 1")

    def test_edit_trip(self):
        response = self.client.post(f"{BAIKAL_URL}edit/", {
            "title": "Байкал: неделя на берегу", "country": "Россия",
            "start_date": "2026-07-10", "end_date": "2026-07-20",
        })
        self.assertRedirects(response, BAIKAL_URL)
        self.assertEqual(Trip.objects.get(pk=1).duration_days, 11)

    def test_edit_missing_trip_is_404(self):
        response = self.client.get("/trips/net-takoi/edit/")
        self.assertEqual(response.status_code, 404)


class TripClassBasedViewsTests(TestCase):
    """ПР13: страницы поездок на классовых представлениях."""

    fixtures = ["travelnotes"]

    def setUp(self):
        self.client.force_login(make_organizer())

    def test_views_are_class_based(self):
        from django.views.generic import (
            CreateView, DetailView, ListView, TemplateView, UpdateView,
        )

        from . import views

        expected = {
            views.TripListView: ListView,
            views.TripDetailView: DetailView,
            views.AvailableTripsView: TemplateView,
            views.TripCreateView: CreateView,
            views.TripUpdateView: UpdateView,
        }
        for view, base in expected.items():
            with self.subTest(view=view.__name__):
                self.assertTrue(issubclass(view, base))

    def test_titles(self):
        response = self.client.get("/trips/baikal-nedelya-na-beregu/")
        self.assertContains(
            response,
            "<title>Байкал: неделя на берегу – Путевые заметки</title>",
        )
        response = self.client.get("/trips/baikal-nedelya-na-beregu/edit/")
        self.assertContains(
            response,
            "<title>Изменение поездки «Байкал: неделя на берегу» – "
            "Путевые заметки</title>",
        )
