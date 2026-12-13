"""Маршруты приложения trips."""
import pytest
from django.urls import resolve, reverse

from trips import views


@pytest.mark.parametrize(
    "name, args, url",
    [
        ("trips:list", [], "/trips/"),
        ("trips:create", [], "/trips/create/"),
        ("trips:available", [], "/trips/available/"),
        ("trips:detail", ["kareliya"], "/trips/kareliya/"),
        ("trips:edit", ["kareliya"], "/trips/kareliya/edit/"),
    ],
)
def test_reverse(name, args, url):
    assert reverse(name, args=args) == url


@pytest.mark.parametrize(
    "url, view",
    [
        ("/trips/", views.TripListView),
        ("/trips/create/", views.TripCreateView),
        ("/trips/available/", views.AvailableTripsView),
        ("/trips/kareliya/", views.TripDetailView),
        ("/trips/kareliya/edit/", views.TripUpdateView),
    ],
)
def test_resolve(url, view):
    assert resolve(url).func.view_class is view


def test_available_is_not_taken_for_slug():
    """Маршрут available/ стоит раньше <slug>/ и не считается поездкой."""
    assert resolve("/trips/available/").url_name == "available"
