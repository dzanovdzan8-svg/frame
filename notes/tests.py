from datetime import date
from io import StringIO

from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase

from travelers.models import Traveler
from trips.models import Trip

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


class LoadPr7DataTests(TestCase):
    def test_transfer_keeps_counts_and_links(self):
        call_command("load_pr7_data", stdout=StringIO())
        call_command("load_pr7_data", stdout=StringIO())
        self.assertEqual(Trip.objects.count(), 3)
        self.assertEqual(Traveler.objects.count(), 2)
        self.assertEqual(Note.objects.count(), 7)
        self.assertEqual(Note.objects.get(pk=6).trip_id, 3)
        self.assertTrue(Note.objects.get(pk=7).is_archived)


class NotePagesTests(TestCase):
    fixtures = ["travelnotes"]

    def test_active_notes_by_default(self):
        response = self.client.get("/notes/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "notes/note_list.html")
        self.assertTemplateUsed(response, "notes/includes/note_status.html")
        self.assertContains(response, "Всего заметок: 6")
        self.assertNotContains(response, "Черновик")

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
        response = self.client.get("/notes/", {"date": "2026-05-03"})
        self.assertContains(response, "Всего заметок: 1")

    def test_wrong_filter_values_do_not_break_page(self):
        response = self.client.get(
            "/notes/", {"trip": "abc", "date": "31-31-2026", "page": "x"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Всего заметок: 6")
        self.assertContains(response, "Неверный формат даты")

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
        response = self.client.get("/notes/")
        self.assertContains(response, "Заметки не найдены.")
        response = self.client.get("/notes/statistics/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Таких поездок пока нет.")
