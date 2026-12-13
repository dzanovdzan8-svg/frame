"""Маршруты пользовательской подсистемы (пространство имён travelers)."""
import pytest
from django.contrib.auth import views as auth_views
from django.urls import resolve, reverse

from travelers import views


@pytest.mark.parametrize(
    "name, url",
    [
        ("travelers:login", "/auth/login/"),
        ("travelers:logout", "/auth/logout/"),
        ("travelers:register", "/auth/register/"),
        ("travelers:register_done", "/auth/register/done/"),
        ("travelers:profile", "/auth/profile/"),
        ("travelers:profile_edit", "/auth/profile/edit/"),
        ("travelers:password_change", "/auth/password/change/"),
        ("travelers:password_reset", "/auth/password/reset/"),
    ],
)
def test_reverse(name, url):
    assert reverse(name) == url


@pytest.mark.parametrize(
    "url, view",
    [
        ("/auth/login/", auth_views.LoginView),
        ("/auth/logout/", auth_views.LogoutView),
        ("/auth/register/", views.RegisterView),
        ("/auth/profile/", views.ProfileView),
        ("/auth/profile/edit/", views.ProfileUpdateView),
        ("/auth/password/change/", auth_views.PasswordChangeView),
        ("/auth/password/reset/", auth_views.PasswordResetView),
    ],
)
def test_resolve(url, view):
    assert resolve(url).func.view_class is view


def test_password_reset_confirm_url():
    url = reverse(
        "travelers:password_reset_confirm",
        kwargs={"uidb64": "MQ", "token": "set-password"},
    )
    assert url == "/auth/password/reset/MQ/set-password/"


def test_login_url_setting(settings):
    """LOGIN_URL указывает на страницу входа приложения."""
    assert reverse(settings.LOGIN_URL) == "/auth/login/"
