"""Маршрут главной страницы."""
from django.urls import resolve, reverse

from homepage.views import IndexView


def test_index_url():
    assert reverse("homepage:index") == "/"


def test_index_url_resolves_to_view():
    match = resolve("/")
    assert match.view_name == "homepage:index"
    assert match.func.view_class is IndexView
