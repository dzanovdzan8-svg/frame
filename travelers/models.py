from django.contrib.auth.models import AbstractUser
from django.db import models


class Traveler(AbstractUser):
    """Путешественник - пользователь сайта и автор заметок.

    Логин, пароль, признаки is_active / is_staff / is_superuser, группы и
    права наследуются от AbstractUser. Поле name - имя для отображения,
    которое использовалось в проекте до ПР14.
    """

    name = models.CharField("имя для отображения", max_length=150)
    email = models.EmailField("электронная почта", unique=True)

    # спрашиваются командой createsuperuser вместе с логином
    REQUIRED_FIELDS = ["email", "name"]

    class Meta:
        ordering = ["name"]
        verbose_name = "путешественник"
        verbose_name_plural = "путешественники"

    def __str__(self):
        return self.name or self.username


def username_from_email(email, exists):
    """Логин из адреса почты: anna@example.com -> anna (anna2, ...).

    exists(login) сообщает, занят ли логин.
    """
    base = (email.split("@")[0] or "traveler")[:140]
    login, number = base, 1
    while exists(login):
        number += 1
        login = f"{base}{number}"
    return login
