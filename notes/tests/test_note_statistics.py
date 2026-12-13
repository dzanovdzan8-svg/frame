"""Страница статистики: счётчики по статусам, поездкам и странам."""
import pytest
from pytest_django.asserts import assertContains, assertTemplateUsed


@pytest.fixture
def mixed_notes(note, draft_note, archived_note, another_note):
    """Заметки с разными статусами: 2 активные, черновик, архивная."""


def test_statistics_opens_for_user(auth_client, mixed_notes):
    response = auth_client.get("/notes/statistics/")
    assert response.status_code == 200
    assertTemplateUsed(response, "notes/statistics.html")


def test_status_counts(auth_client, mixed_notes):
    response = auth_client.get("/notes/statistics/")
    assert response.context["status_counts"] == {
        "active": 2, "draft": 1, "archived": 1,
    }
    assertContains(response, "Активных заметок: 2")
    assertContains(response, "Черновиков: 1")
    assertContains(response, "В архиве: 1")


def test_trip_without_notes_is_counted(auth_client, mixed_notes,
                                       another_trip):
    response = auth_client.get("/notes/statistics/")
    stats = {item.title: item.notes_count
             for item in response.context["trip_stats"]}
    assert stats == {"Карелия на байдарках": 2, "Ереван на выходные": 0}


def test_summary_on_fixture_data(client, travel_data):
    response = client.get("/notes/statistics/")
    assertContains(response, "Активных заметок: 6")
    assertContains(response, "в среднем 6,7 дн.")
    assertContains(response, "Россия: поездок 2")
    assertContains(response, "всего 17 дн.")
    assertContains(response, "Байкал: неделя на берегу – 3")


def test_empty_database(client, db):
    response = client.get("/notes/statistics/")
    assert response.status_code == 200
    assertContains(response, "Таких поездок пока нет.")


def test_latest_notes_are_only_visible_ones(auth_client, note,
                                            another_note):
    """В блоке «Последние заметки» нет ссылок на чужие заметки:
    их карточки пользователю всё равно недоступны (404)."""
    response = auth_client.get("/notes/statistics/")
    assert list(response.context["latest_notes"]) == [note]
    assertContains(response, f'href="/notes/{note.pk}/"')
    assert f'href="/notes/{another_note.pk}/"' not in (
        response.content.decode()
    )


def test_guest_sees_counts_without_note_links(client, note):
    response = client.get("/notes/statistics/")
    assert response.status_code == 200
    assertContains(response, "Активных заметок: 1")
    assert not response.context["latest_notes"]
    assert f'href="/notes/{note.pk}/"' not in response.content.decode()
