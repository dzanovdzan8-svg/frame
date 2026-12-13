"""Пользовательская модель Traveler."""
import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser
from django.db import IntegrityError

from travelers.models import Traveler, username_from_email


def test_custom_user_model():
    assert settings.AUTH_USER_MODEL == "travelers.Traveler"
    assert get_user_model() is Traveler
    assert issubclass(Traveler, AbstractUser)


def test_user_creation(user):
    assert user.pk is not None
    assert user.username == "olga"
    assert user.email == "olga@example.com"
    assert user.is_active
    assert not user.is_staff
    assert not user.is_superuser


def test_password_is_hashed(user, password):
    """В базе хранится хеш, исходный пароль проходит проверку."""
    assert user.password != password
    assert user.password.startswith("pbkdf2_sha256$")
    assert user.check_password(password)
    assert not user.check_password("wrong-password")


def test_user_str_is_display_name(user):
    # __str__ возвращает имя для отображения, а не логин
    assert str(user) == "Ольга Ветрова"


def test_user_str_falls_back_to_username(make_user):
    assert str(make_user("noname", name="")) == "noname"


def test_email_is_unique(user, make_user):
    with pytest.raises(IntegrityError):
        make_user("olga2", email="olga@example.com")


def test_superuser(db):
    admin = Traveler.objects.create_superuser(
        "boss", "boss@example.com", "Boss-pass-2026", name="Начальник"
    )
    assert admin.is_staff and admin.is_superuser


def test_fixture_travelers_have_no_password(anna):
    """Путешественники из данных ПР7: пароль ещё не задан."""
    assert anna.username == "anna"
    assert anna.name == "Анна Смирнова"
    assert not anna.has_usable_password()
    assert anna.notes.count() == 4


@pytest.mark.parametrize(
    "email, taken, expected",
    [
        ("anna@example.com", set(), "anna"),
        ("anna@example.com", {"anna"}, "anna2"),
        ("anna@example.com", {"anna", "anna2"}, "anna3"),
        ("@example.com", set(), "traveler"),
    ],
)
def test_username_from_email(email, taken, expected):
    assert username_from_email(email, taken.__contains__) == expected
