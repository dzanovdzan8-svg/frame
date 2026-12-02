from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from travelnotes.forms import BootstrapFormMixin

from .models import Traveler


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    """Форма входа: стандартная проверка логина и пароля Django,
    изменены только подписи и подсказки полей."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"
        self.fields["username"].widget.attrs["placeholder"] = "например, anna"
        self.fields["password"].label = "Пароль"


class EmailCheckMixin:
    """Адрес почты уникален без учёта регистра букв."""

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        others = Traveler.objects.filter(email__iexact=email)
        if self.instance.pk:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise ValidationError(
                "Путешественник с таким адресом уже зарегистрирован."
            )
        return email

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if len(name) < 2:
            raise ValidationError("Имя должно содержать хотя бы 2 буквы.")
        return name


class RegisterForm(BootstrapFormMixin, EmailCheckMixin, UserCreationForm):
    """Регистрация: логин, имя, почта и пароль с подтверждением.

    UserCreationForm проверяет уникальность логина, совпадение паролей
    и валидаторы паролей из AUTH_PASSWORD_VALIDATORS.
    """

    class Meta(UserCreationForm.Meta):
        model = Traveler
        fields = ("username", "name", "email")
        labels = {
            "username": "Логин",
            "name": "Имя для отображения",
            "email": "Электронная почта",
        }
        help_texts = {
            "username": "Латинские буквы, цифры и символы @ . + - _",
            "email": "Нужна для восстановления пароля.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True


class ProfileForm(BootstrapFormMixin, EmailCheckMixin, forms.ModelForm):
    """Профиль: менять можно только имя и почту, логин - нельзя."""

    class Meta:
        model = Traveler
        fields = ("name", "email")
        labels = {
            "name": "Имя для отображения",
            "email": "Электронная почта",
        }
