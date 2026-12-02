"""Помощники для тестов: пользователи с нужными правами (ПР14)."""
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command

TEST_PASSWORD = "Trip-pass-2026"


def make_user(username, group=None, **extra):
    """Новый пользователь; при необходимости - член группы из
    команды setup_groups."""
    extra.setdefault("name", username.capitalize())
    extra.setdefault("email", f"{username}@example.com")
    user = get_user_model().objects.create_user(
        username=username, password=TEST_PASSWORD, **extra
    )
    if group:
        call_command("setup_groups", stdout=StringIO())
        user.groups.add(Group.objects.get(name=group))
    return user


def make_moderator():
    return make_user("moder", group="Модераторы заметок")


def make_organizer():
    return make_user("organizer", group="Организаторы поездок")


def fixture_user(pk):
    """Путешественник из фикстуры: 1 - Анна, 2 - Иван."""
    return get_user_model().objects.get(pk=pk)
