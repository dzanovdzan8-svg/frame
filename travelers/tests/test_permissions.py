"""Группы и разрешения: организатор поездок, модератор заметок."""
from io import StringIO

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from pytest_django.asserts import (
    assertContains,
    assertNotContains,
    assertTemplateUsed,
)

pytestmark = pytest.mark.access


def test_setup_groups_is_idempotent(db):
    out = StringIO()
    call_command("setup_groups", stdout=out)
    call_command("setup_groups", stdout=out)
    assert Group.objects.count() == 2
    moderators = Group.objects.get(name="Модераторы заметок")
    assert set(
        moderators.permissions.values_list("codename", flat=True)
    ) == {"view_note", "view_all_notes"}
    assert "обновлена" in out.getvalue()


@pytest.mark.parametrize("url", ["/trips/create/", "/trips/{slug}/edit/"])
def test_guest_redirected_to_login(client, trip, url):
    url = url.format(slug=trip.slug)
    response = client.get(url)
    assert response.status_code == 302
    assert response.url == f"/auth/login/?next={url}"


@pytest.mark.parametrize("url", ["/trips/create/", "/trips/{slug}/edit/"])
def test_user_without_permission_gets_403(auth_client, trip, url):
    response = auth_client.get(url.format(slug=trip.slug))
    assert response.status_code == 403
    assertTemplateUsed(response, "403.html")


def test_user_without_permission_cannot_post(auth_client, trip):
    response = auth_client.post(f"/trips/{trip.slug}/edit/", {
        "title": "Захват", "country": trip.country,
        "start_date": "2027-06-01", "end_date": "2027-06-07",
    })
    assert response.status_code == 403
    trip.refresh_from_db()
    assert trip.title == "Карелия на байдарках"


def test_regular_user_has_no_trip_links(auth_client, trip):
    response = auth_client.get("/trips/")
    assert not response.context["can_manage_trips"]
    assertNotContains(response, "+ Новая поездка")
    assertNotContains(response, 'href="/trips/create/"')


def test_organizer_can_create_trips(client, organizer):
    assert organizer.has_perm("trips.add_trip")
    assert organizer.has_perm("trips.change_trip")
    assert not organizer.has_perm("trips.delete_trip")
    client.force_login(organizer)
    response = client.get("/")
    # переменная собственного контекстного процессора
    assert response.context["can_manage_trips"]
    assertContains(response, 'href="/trips/create/"')
    assert client.get("/trips/create/").status_code == 200
    assertContains(client.get("/trips/"), "+ Новая поездка")


def test_moderator_permissions(moderator):
    assert moderator.has_perm("notes.view_all_notes")
    assert not moderator.has_perm("notes.change_note")
    assert not moderator.has_perm("trips.add_trip")
