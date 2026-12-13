"""Общие фикстуры тестов «Путевых заметок» (ПР15).

Пользователи, поездки и заметки создаются в тестовой базе данных,
которую pytest-django готовит перед запуском и очищает после каждого
теста. Рабочая база db.sqlite3 тестами не используется.
"""
from datetime import date
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client

from notes.models import Note
from trips.models import Trip

User = get_user_model()

TEST_PASSWORD = "Trip-pass-2026"

# день поездки trip, на который заведены заметки из фикстур
NOTE_DAY = date(2027, 6, 3)


@pytest.fixture
def password():
    """Пароль всех тестовых пользователей."""
    return TEST_PASSWORD


@pytest.fixture
def make_user(db):
    """Фабрика пользователей: make_user("olga", group="...")."""

    def factory(username, group=None, **extra):
        extra.setdefault("name", username.capitalize())
        extra.setdefault("email", f"{username}@example.com")
        user = User.objects.create_user(
            username=username, password=TEST_PASSWORD, **extra
        )
        if group:
            # группы и их права создаёт команда из ПР14
            call_command("setup_groups", stdout=StringIO())
            user.groups.add(Group.objects.get(name=group))
        return user

    return factory


@pytest.fixture
def user(make_user):
    """Основной тестовый путешественник."""
    return make_user("olga", name="Ольга Ветрова")


@pytest.fixture
def another_user(make_user):
    """Второй путешественник - для проверок чужих данных."""
    return make_user("pavel", name="Павел Орлов")


@pytest.fixture
def moderator(make_user):
    """Член группы «Модераторы заметок» (право view_all_notes)."""
    return make_user("moder", group="Модераторы заметок")


@pytest.fixture
def organizer(make_user):
    """Член группы «Организаторы поездок» (add_trip, change_trip)."""
    return make_user("organizer", group="Организаторы поездок")


@pytest.fixture
def trip(db):
    """Поездка на 7 дней."""
    return Trip.objects.create(
        title="Карелия на байдарках",
        country="Россия",
        start_date=date(2027, 6, 1),
        end_date=date(2027, 6, 7),
    )


@pytest.fixture
def another_trip(db):
    """Вторая поездка, в другой стране."""
    return Trip.objects.create(
        title="Ереван на выходные",
        country="Армения",
        start_date=date(2027, 8, 13),
        end_date=date(2027, 8, 15),
    )


def create_note(trip, traveler, status, note_date=NOTE_DAY, **extra):
    extra.setdefault("text", "Прошли первые порог и озеро")
    return Note.objects.create(
        trip=trip,
        traveler=traveler,
        note_date=note_date,
        status=status,
        **extra,
    )


@pytest.fixture
def make_note(db):
    """Фабрика заметок: make_note(trip, traveler, status, note_date=...)."""
    return create_note


@pytest.fixture
def note(trip, user):
    """Активная заметка пользователя user: занимает день NOTE_DAY."""
    return create_note(trip, user, Note.Status.ACTIVE)


@pytest.fixture
def draft_note(trip, user):
    """Черновик на тот же день: день не занимает."""
    return create_note(trip, user, Note.Status.DRAFT, text="Набросок")


@pytest.fixture
def archived_note(trip, user):
    """Архивная заметка на тот же день: день не занимает."""
    return create_note(trip, user, Note.Status.ARCHIVED, text="Старое")


@pytest.fixture
def another_note(trip, another_user):
    """Активная заметка другого пользователя на следующий день."""
    return create_note(
        trip,
        another_user,
        Note.Status.ACTIVE,
        note_date=date(2027, 6, 4),
        text="Заметка Павла о стоянке",
    )


@pytest.fixture
def auth_client(client, user):
    """Клиент, авторизованный как user."""
    client.force_login(user)
    return client


@pytest.fixture
def another_client(another_user):
    """Отдельный клиент, авторизованный как another_user."""
    other = Client()
    other.force_login(another_user)
    return other


@pytest.fixture
def travel_data(db):
    """Учебный набор данных проекта из fixtures/travelnotes.json:
    3 поездки, Анна (pk=1) и Иван (pk=2), 7 заметок (№7 в архиве).

    Записи фикстуры имеют явные pk, поэтому travel_data указывается в
    параметрах теста раньше фикстур, создающих других пользователей.
    """
    call_command("loaddata", "travelnotes", verbosity=0)


@pytest.fixture
def anna(travel_data):
    return User.objects.get(pk=1)


@pytest.fixture
def ivan(travel_data):
    return User.objects.get(pk=2)
