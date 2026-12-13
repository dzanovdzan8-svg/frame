"""Главная страница, общий шаблон и страница 404."""
from django.urls import reverse
from pytest_django.asserts import assertContains, assertTemplateUsed


def test_homepage_opens(client, db):
    """Главная страница доступна гостю.

    Фикстура db нужна: контекстный процессор site_summary считает
    поездки и заметки для навигации.
    """
    response = client.get(reverse("homepage:index"))
    assert response.status_code == 200


def test_homepage_uses_templates(client, db):
    response = client.get("/")
    assertTemplateUsed(response, "homepage/index.html")
    assertTemplateUsed(response, "base.html")
    assertTemplateUsed(response, "includes/navigation.html")


def test_homepage_title_and_links(client, db):
    response = client.get("/")
    assertContains(response, "<title>Главная – Путевые заметки</title>")
    assertContains(response, 'href="/trips/"')
    assertContains(response, 'href="/auth/login/"')
    assertContains(response, 'href="/notes/statistics/"')


def test_static_files_are_linked(client, db):
    response = client.get("/")
    assertContains(response, "/static/homepage/css/style.css")
    assertContains(response, "/static/homepage/js/main.js")
    assertContains(response, "/static/homepage/img/logo.png")


def test_navigation_counters(client, trip, another_trip):
    response = client.get("/")
    assert response.context["nav_trips_count"] == 2
    # гость не видит ни одной заметки
    assert response.context["nav_active_notes_count"] == 0


def test_custom_404_page(client, db, settings):
    settings.DEBUG = False
    response = client.get("/nonexistent/")
    assert response.status_code == 404
    assertTemplateUsed(response, "404.html")
    assertContains(response, "страница не найдена", status_code=404)
