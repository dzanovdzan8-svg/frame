from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from travelers.models import Traveler
from travelnotes.testing import fixture_user, make_moderator, make_user
from trips.models import Trip

from .forms import NoteForm
from .models import Note


class NoteModelTests(TestCase):
    fixtures = ["travelnotes"]

    def test_related_objects(self):
        note = Note.objects.select_related("trip", "traveler").get(pk=1)
        self.assertEqual(note.trip.title, "Байкал: неделя на берегу")
        self.assertEqual(note.traveler.name, "Анна Смирнова")
        self.assertEqual(note.traveler.notes.count(), 4)

    def test_one_active_note_per_day(self):
        with self.assertRaises(IntegrityError):
            Note.objects.create(
                trip_id=1, traveler_id=2, note_date=date(2026, 7, 12)
            )

    def test_archived_note_does_not_block_day(self):
        Note.objects.get(pk=1).archive()
        Note.objects.create(
            trip_id=1, traveler_id=2, note_date=date(2026, 7, 12)
        )
        self.assertEqual(
            Note.objects.filter(note_date=date(2026, 7, 12)).count(), 2
        )

    def test_crud(self):
        note = Note.objects.create(
            trip_id=2, traveler_id=1, note_date=date(2026, 9, 4),
            text="Первый день",
        )
        note.text = "Изменённый текст"
        note.save()
        self.assertEqual(
            Note.objects.get(pk=note.pk).text, "Изменённый текст"
        )
        note.delete()
        self.assertFalse(Note.objects.filter(pk=note.pk).exists())


class NoteQuerySetTests(TestCase):
    fixtures = ["travelnotes"]

    def test_status_methods(self):
        self.assertEqual(Note.objects.active().count(), 6)
        self.assertEqual(Note.objects.archived().count(), 1)
        self.assertEqual(Note.objects.drafts().count(), 0)

    def test_blocking_excludes_checked_note(self):
        day = date(2026, 7, 12)
        self.assertTrue(Note.objects.blocking(1, day).exists())
        self.assertFalse(
            Note.objects.blocking(1, day, exclude_pk=1).exists()
        )

    def test_draft_does_not_block_day(self):
        Note.objects.filter(pk=1).update(status=Note.Status.DRAFT)
        self.assertFalse(
            Note.objects.blocking(1, date(2026, 7, 12)).exists()
        )

    def test_with_related_uses_one_query(self):
        with self.assertNumQueries(1):
            names = [
                (note.trip.title, note.traveler.name)
                for note in Note.objects.with_related()
            ]
        self.assertEqual(len(names), 7)


class LoadPr7DataTests(TestCase):
    def test_transfer_keeps_counts_and_links(self):
        call_command("load_pr7_data", stdout=StringIO())
        call_command("load_pr7_data", stdout=StringIO())
        self.assertEqual(Trip.objects.count(), 3)
        self.assertEqual(Traveler.objects.count(), 2)
        self.assertEqual(Note.objects.count(), 7)
        self.assertEqual(Note.objects.get(pk=6).trip_id, 3)
        self.assertEqual(
            Note.objects.get(pk=7).status, Note.Status.ARCHIVED
        )


class NotePagesTests(TestCase):
    """Список и карточки глазами модератора, который видит все заметки."""

    fixtures = ["travelnotes"]

    def setUp(self):
        self.client.force_login(make_moderator())

    def test_active_notes_by_default(self):
        response = self.client.get("/notes/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "notes/note_list.html")
        self.assertTemplateUsed(response, "notes/includes/note_status.html")
        self.assertContains(response, "Всего заметок: 6")
        self.assertNotContains(response, "Черновик, заменён")

    def test_all_and_archived_filters(self):
        response = self.client.get("/notes/", {"status": "all"})
        self.assertContains(response, "Всего заметок: 7")
        response = self.client.get("/notes/", {"status": "archived"})
        self.assertContains(response, "Всего заметок: 1")
        self.assertContains(response, "В архиве")

    def test_unknown_status_falls_back_to_active(self):
        response = self.client.get("/notes/", {"status": "'; DROP"})
        self.assertContains(response, "Всего заметок: 6")

    def test_filters_by_trip_traveler_and_date(self):
        response = self.client.get("/notes/", {"trip": 1})
        self.assertContains(response, "Всего заметок: 3")
        response = self.client.get("/notes/", {"trip": 1, "traveler": 1})
        self.assertContains(response, "Всего заметок: 2")
        response = self.client.get(
            "/notes/", {"date_from": "2026-05-03", "date_to": "2026-07-12"}
        )
        self.assertContains(response, "Всего заметок: 2")

    def test_wrong_filter_values_do_not_break_page(self):
        response = self.client.get(
            "/notes/",
            {"trip": "abc", "date_from": "31-31-2026"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Всего заметок: 6")
        self.assertContains(response, "Фильтр содержит ошибки")
        self.assertTrue(response.context["form"].has_error("date_from"))
        self.assertTrue(response.context["form"].has_error("trip"))

    def test_period_start_after_end_is_error(self):
        response = self.client.get(
            "/notes/", {"date_from": "2026-08-01", "date_to": "2026-07-01"}
        )
        self.assertContains(response, "не может быть позже")
        self.assertContains(response, "Всего заметок: 6")

    def test_search_in_text(self):
        response = self.client.get("/notes/", {"q": "байкале"})
        self.assertContains(response, "Всего заметок: 1")

    def test_pagination_keeps_filters(self):
        response = self.client.get("/notes/", {"sort": "-date"})
        self.assertEqual(len(response.context["notes"]), 5)
        self.assertContains(response, "?sort=-date&amp;page=2")
        response = self.client.get("/notes/", {"sort": "-date", "page": 2})
        self.assertEqual(len(response.context["notes"]), 1)

    def test_note_detail_joins_trip_and_author(self):
        response = self.client.get("/notes/1/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "notes/note_detail.html")
        self.assertContains(response, "Анна Смирнова")
        self.assertContains(response, "Байкал")
        self.assertContains(response, "Активна")

    def test_missing_note_returns_404(self):
        response = self.client.get("/notes/9999/")
        self.assertEqual(response.status_code, 404)

    def test_statistics_page(self):
        response = self.client.get("/notes/statistics/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "notes/statistics.html")
        self.assertContains(response, "Активных заметок: 6")
        self.assertContains(response, "в среднем 6,7 дн.")
        self.assertContains(response, "Россия: поездок 2")
        self.assertContains(response, "всего 17 дн.")
        self.assertContains(response, "Байкал: неделя на берегу – 3")
        self.assertContains(response, "Черновиков: 0")
        self.assertContains(response, "В архиве: 1")

    def test_statistics_includes_trip_without_notes(self):
        Note.objects.filter(trip_id=2).delete()
        response = self.client.get("/notes/statistics/")
        stats = {
            trip.title: trip.notes_count
            for trip in response.context["trip_stats"]
        }
        self.assertEqual(stats["Стамбул за выходные"], 0)


class EmptyNotesTests(TestCase):
    def test_empty_database_does_not_break_pages(self):
        self.client.force_login(make_user("newbie"))
        response = self.client.get("/notes/")
        self.assertContains(response, "Заметки не найдены.")
        response = self.client.get("/notes/statistics/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Таких поездок пока нет.")


class AdminTests(TestCase):
    fixtures = ["travelnotes"]

    def setUp(self):
        user = get_user_model().objects.create_superuser(
            "admin", "admin@example.com", "test-password"
        )
        self.client.force_login(user)

    def test_admin_lists_open(self):
        for url in (
            "/admin/",
            "/admin/trips/trip/",
            "/admin/travelers/traveler/",
            "/admin/notes/note/",
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)

    def test_admin_search_and_filter(self):
        response = self.client.get("/admin/notes/note/", {"q": "Байкале"})
        self.assertContains(response, "Ледяная вода")
        response = self.client.get(
            "/admin/notes/note/", {"status__exact": "archived"}
        )
        self.assertContains(response, "Черновик, заменён")
        self.assertNotContains(response, "Ледяная вода")

    def test_trip_card_shows_inline_notes(self):
        response = self.client.get("/admin/trips/trip/1/change/")
        self.assertContains(response, "Дошли до мыса Бурхан")

    def test_admin_note_list_has_no_n_plus_one(self):
        # число запросов не растёт вместе с числом заметок:
        # поездка и автор приходят в одном запросе через JOIN
        with CaptureQueriesContext(connection) as before:
            self.client.get("/admin/notes/note/")
        for day in range(4, 9):
            Note.objects.create(
                trip_id=3, traveler_id=2, note_date=date(2026, 5, day)
            )
        with CaptureQueriesContext(connection) as after:
            self.client.get("/admin/notes/note/")
        self.assertEqual(len(before), len(after))

    def test_make_active_action_respects_busy_day(self):
        Note.objects.create(
            trip_id=3,
            traveler_id=1,
            note_date=date(2026, 5, 4),
            status=Note.Status.DRAFT,
        )
        self.client.post(
            "/admin/notes/note/",
            {"action": "make_active", "_selected_action": ["7"]},
        )
        # день 2026-05-03 занят заметкой №6, поэтому №7 остаётся в архиве
        self.assertEqual(
            Note.objects.get(pk=7).status, Note.Status.ARCHIVED
        )


class NoteFormTests(TestCase):
    fixtures = ["travelnotes"]

    def make(self, instance=None, **changes):
        data = {
            "trip": 1,
            "note_date": "2026-07-15",
            "text": "Тропа вдоль берега",
            "status": "active",
        }
        data.update(changes)
        return NoteForm(data, instance=instance)

    def test_valid_form(self):
        self.assertTrue(self.make().is_valid())

    def test_date_outside_trip(self):
        form = self.make(note_date="2026-08-01")
        self.assertFalse(form.is_valid())
        self.assertIn("note_date", form.errors)

    def test_busy_day_is_rejected_once(self):
        form = self.make(note_date="2026-07-12")
        self.assertFalse(form.is_valid())
        self.assertEqual(len(form.non_field_errors()), 1)
        self.assertIn("уже есть активная заметка", form.non_field_errors()[0])

    def test_draft_on_busy_day_is_allowed(self):
        self.assertTrue(
            self.make(note_date="2026-07-12", status="draft").is_valid()
        )

    def test_edit_does_not_conflict_with_itself(self):
        note = Note.objects.get(pk=1)
        form = self.make(
            instance=note, note_date="2026-07-12",
            text="Новый текст заметки",
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_short_text_and_missing_fields(self):
        form = NoteForm({"text": "ок"})
        self.assertFalse(form.is_valid())
        self.assertNotIn("traveler", form.fields)
        for field in ("trip", "note_date", "text"):
            self.assertIn(field, form.errors)


class NoteCrudViewsTests(TestCase):
    """Создание и изменение своих заметок (вход под Анной)."""

    fixtures = ["travelnotes"]

    def setUp(self):
        self.anna = fixture_user(1)
        self.client.force_login(self.anna)

    def test_create_get_shows_form_with_csrf(self):
        response = self.client.get(
            "/notes/create/", {"trip": 1, "date": "2026-07-15"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "notes/note_form.html")
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertEqual(response.context["form"].initial["trip"], 1)

    def test_create_post_saves_and_redirects(self):
        response = self.client.post("/notes/create/", {
            "trip": 1, "traveler": 2, "note_date": "2026-07-15",
            "text": "Тропа вдоль берега", "status": "active",
        })
        note = Note.objects.latest("id")
        self.assertRedirects(response, f"/notes/{note.pk}/")
        self.assertEqual(note.text, "Тропа вдоль берега")
        # автор - текущий пользователь, подставить чужой id нельзя
        self.assertEqual(note.traveler, self.anna)

    def test_invalid_post_does_not_save(self):
        response = self.client.post("/notes/create/", {
            "trip": 1, "traveler": 2, "note_date": "2026-07-12",
            "text": "Ещё одна", "status": "active",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "уже есть активная заметка")
        self.assertEqual(Note.objects.count(), 7)

    def test_edit_note(self):
        response = self.client.post("/notes/1/edit/", {
            "trip": 1, "traveler": 1, "note_date": "2026-07-12",
            "text": "Исправленный текст", "status": "active",
        })
        self.assertRedirects(response, "/notes/1/")
        self.assertEqual(Note.objects.get(pk=1).text, "Исправленный текст")

    def test_archive_requires_post_and_frees_day(self):
        self.assertEqual(self.client.get("/notes/1/archive/").status_code,
                         405)
        response = self.client.post("/notes/1/archive/", follow=True)
        self.assertContains(response, "перенесена в архив")
        self.assertEqual(Note.objects.get(pk=1).status, "archived")
        response = self.client.get(
            "/trips/available/", {"date": "2026-07-12"}
        )
        self.assertContains(response, "Байкал")

    def test_delete_with_confirmation(self):
        response = self.client.get("/notes/7/delete/")
        self.assertContains(response, "Удалить заметку №7?")
        response = self.client.post("/notes/7/delete/")
        self.assertRedirects(response, reverse("notes:list"))
        self.assertFalse(Note.objects.filter(pk=7).exists())

    def test_missing_note_pages_return_404(self):
        for url in ("/notes/999/edit/", "/notes/999/delete/"):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(
            self.client.post("/notes/999/archive/").status_code, 404
        )

    def test_csrf_is_enforced(self):
        client = self.client_class(enforce_csrf_checks=True)
        response = client.post("/notes/1/archive/")
        self.assertEqual(response.status_code, 403)


class ClassBasedViewsTests(TestCase):
    """ПР13: представления на основе классов и примесь DataMixin."""

    fixtures = ["travelnotes"]

    def setUp(self):
        self.client.force_login(fixture_user(1))

    def test_pages_use_class_based_views(self):
        from django.views.generic import (
            CreateView, DetailView, ListView, TemplateView, UpdateView,
        )
        from homepage.views import IndexView
        from travelnotes.utils import DataMixin

        from . import views

        expected = {
            IndexView: TemplateView,
            views.NoteListView: ListView,
            views.NoteDetailView: DetailView,
            views.NoteCreateView: CreateView,
            views.NoteUpdateView: UpdateView,
            views.StatisticsView: TemplateView,
        }
        for view, base in expected.items():
            with self.subTest(view=view.__name__):
                self.assertTrue(issubclass(view, base))
                self.assertTrue(issubclass(view, DataMixin))
                # примесь стоит раньше базового класса Django, поэтому
                # её get_context_data() вызывается первой (перед ней
                # могут стоять только примеси доступа из ПР14)
                mro = view.__mro__
                self.assertLess(mro.index(DataMixin), mro.index(base))

    def test_titles_come_from_mixin(self):
        pages = {
            "/": "<title>Главная – Путевые заметки</title>",
            "/notes/": "<title>Заметки – Путевые заметки</title>",
            "/auth/register/": "<title>Регистрация – Путевые заметки</title>",
            "/auth/profile/": "<title>Профиль – Путевые заметки</title>",
            "/notes/1/": "<title>Заметка №1 – Путевые заметки</title>",
            "/notes/create/": "<title>Новая заметка – Путевые заметки</title>",
            "/notes/1/edit/":
                "<title>Изменение заметки №1 – Путевые заметки</title>",
            "/notes/statistics/":
                "<title>Статистика – Путевые заметки</title>",
        }
        for url, title in pages.items():
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), title, html=False)

    def test_list_view_pagination_context(self):
        self.client.force_login(make_moderator())
        response = self.client.get("/notes/", {"status": "all"})
        self.assertTrue(response.context["is_paginated"])
        self.assertEqual(response.context["paginator"].num_pages, 2)
        self.assertEqual(response.context["page_obj"].number, 1)
        self.assertEqual(response.context["active_count"], 6)
        self.assertContains(response, "Активных: 6")

    def test_wrong_page_number_returns_404(self):
        for page in ("x", "99"):
            with self.subTest(page=page):
                response = self.client.get("/notes/", {"page": page})
                self.assertEqual(response.status_code, 404)

    def test_empty_filter_result_is_allowed(self):
        response = self.client.get("/notes/", {"q": "нет такого текста"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Заметки не найдены.")

    def test_update_view_keeps_form_errors_and_data(self):
        response = self.client.post("/notes/1/edit/", {
            "trip": 1,
            "traveler": 1,
            "note_date": "2026-07-13",
            "text": "Пытаюсь занять чужой день",
            "status": "active",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "уже есть активная заметка")
        self.assertContains(response, "Пытаюсь занять чужой день")
        self.assertEqual(
            Note.objects.get(pk=1).note_date, date(2026, 7, 12)
        )
