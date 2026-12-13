"""Разграничение доступа к заметкам: два пользователя и модератор.

Свою заметку автор видит и изменяет; чужая заметка не попадает в
выборку (404), её данные и статус после запросов не меняются.
"""
import pytest
from pytest_django.asserts import assertContains, assertNotContains

from notes.models import Note

pytestmark = pytest.mark.access


@pytest.mark.parametrize(
    "url",
    ["/notes/", "/notes/{pk}/", "/notes/create/", "/notes/{pk}/edit/",
     "/notes/{pk}/delete/"],
)
def test_guest_is_redirected_to_login(client, note, url):
    url = url.format(pk=note.pk)
    response = client.get(url)
    assert response.status_code == 302
    assert response.url == f"/auth/login/?next={url}"


def test_guest_cannot_archive(client, note):
    response = client.post(f"/notes/{note.pk}/archive/")
    assert response.status_code == 302
    note.refresh_from_db()
    assert note.status == Note.Status.ACTIVE


def test_own_note_is_open_foreign_is_404(auth_client, note, another_note):
    assert auth_client.get(f"/notes/{note.pk}/").status_code == 200
    assert auth_client.get(f"/notes/{another_note.pk}/").status_code == 404


@pytest.mark.parametrize("action", ["edit", "delete"])
def test_foreign_note_forms_are_404(auth_client, another_note, action):
    response = auth_client.get(f"/notes/{another_note.pk}/{action}/")
    assert response.status_code == 404


def test_cannot_edit_foreign_note(auth_client, another_note):
    response = auth_client.post(f"/notes/{another_note.pk}/edit/", {
        "trip": another_note.trip.pk, "note_date": "2027-06-05",
        "text": "Чужой текст", "status": "draft",
    })
    assert response.status_code == 404
    another_note.refresh_from_db()
    assert another_note.text == "Заметка Павла о стоянке"
    assert another_note.status == Note.Status.ACTIVE


def test_cannot_archive_foreign_note(auth_client, another_note):
    response = auth_client.post(f"/notes/{another_note.pk}/archive/")
    assert response.status_code == 404
    another_note.refresh_from_db()
    assert another_note.status == Note.Status.ACTIVE


def test_cannot_delete_foreign_note(auth_client, another_note):
    response = auth_client.post(f"/notes/{another_note.pk}/delete/")
    assert response.status_code == 404
    assert Note.objects.filter(pk=another_note.pk).exists()


def test_each_user_sees_own_list(auth_client, another_client, note,
                                 another_note):
    """Одна и та же страница у двух пользователей - разные данные."""
    own = auth_client.get("/notes/").context["notes"]
    foreign = another_client.get("/notes/").context["notes"]
    assert [item["id"] for item in own] == [note.pk]
    assert [item["id"] for item in foreign] == [another_note.pk]


def test_navigation_counter_is_personal(auth_client, note, another_note):
    response = auth_client.get("/")
    assert response.context["nav_active_notes_count"] == 1


def test_moderator_sees_all_but_cannot_edit(client, moderator, note):
    assert moderator.has_perm("notes.view_all_notes")
    client.force_login(moderator)
    response = client.get(f"/notes/{note.pk}/")
    assert response.status_code == 200
    assertContains(response, "доступен только просмотр")
    assertNotContains(response, f'href="/notes/{note.pk}/edit/"')
    assert client.get(f"/notes/{note.pk}/edit/").status_code == 404
    assert client.post(f"/notes/{note.pk}/archive/").status_code == 404


def test_filter_by_author_ignored_for_regular_user(auth_client, note,
                                                   another_note,
                                                   another_user):
    """Параметр traveler не открывает чужие заметки."""
    response = auth_client.get("/notes/", {"traveler": another_user.pk})
    assert "traveler" not in response.context["form"].fields
    assert [item["id"] for item in response.context["notes"]] == [note.pk]
