"""Регистрация, вход, выход, профиль и пароли."""
import re

import pytest
from django.urls import reverse
from pytest_django.asserts import (
    assertContains,
    assertNotContains,
    assertRedirects,
    assertTemplateUsed,
)

from travelers.models import Traveler

NEW_PASSWORD = "Baikal-2026-new"


# --- регистрация -------------------------------------------------------

def test_register_page_opens(client, db):
    response = client.get(reverse("travelers:register"))
    assert response.status_code == 200
    assertTemplateUsed(response, "travelers/register.html")
    assert "password2" in response.context["form"].fields


def test_successful_registration(client, db):
    response = client.post("/auth/register/", {
        "username": "nina", "name": "Нина Белова",
        "email": "Nina@Example.com",
        "password1": NEW_PASSWORD, "password2": NEW_PASSWORD,
    })
    assertRedirects(response, "/auth/register/done/")
    user = Traveler.objects.get(username="nina")
    assert user.email == "nina@example.com"
    assert user.check_password(NEW_PASSWORD)
    assert not user.is_staff
    assertContains(client.get("/auth/register/done/"),
                   "Регистрация завершена")


def test_registration_with_taken_login_and_email(client, user):
    response = client.post("/auth/register/", {
        "username": "olga", "name": "Ольга", "email": "OLGA@example.com",
        "password1": NEW_PASSWORD, "password2": NEW_PASSWORD,
    })
    assert response.status_code == 200
    form = response.context["form"]
    assert form.has_error("username")
    assert form.has_error("email")
    assert Traveler.objects.count() == 1


# --- вход и выход ------------------------------------------------------

def test_login_page_opens(client, db):
    """Фикстура db нужна: базовый шаблон использует контекстный
    процессор, который обращается к базе данных."""
    response = client.get(reverse("travelers:login"))
    assert response.status_code == 200
    assertTemplateUsed(response, "travelers/login.html")
    assertContains(response, "Забыли пароль?")


def test_login_with_correct_credentials(client, user, password):
    response = client.post(
        "/auth/login/", {"username": "olga", "password": password},
        follow=True,
    )
    assertRedirects(response, "/")
    assert response.context["user"] == user
    assert response.context["user"].is_authenticated
    assertContains(response, "Ольга Ветрова")
    assertContains(response, "Выйти")
    assert "_auth_user_id" in client.session


def test_login_with_wrong_password(client, user):
    response = client.post(
        "/auth/login/", {"username": "olga", "password": "wrong"}
    )
    assert response.status_code == 200
    assert not response.context["user"].is_authenticated
    assert response.context["form"].non_field_errors()


def test_login_redirects_to_next(client, user, password):
    response = client.get("/notes/")
    assertRedirects(response, "/auth/login/?next=/notes/")
    response = client.post(
        "/auth/login/?next=/notes/",
        {"username": "olga", "password": password, "next": "/notes/"},
    )
    assertRedirects(response, "/notes/")


def test_logged_in_user_is_redirected_from_login(auth_client):
    response = auth_client.get("/auth/login/")
    assertRedirects(response, "/")


def test_logout_only_by_post(auth_client):
    assert auth_client.get("/auth/logout/").status_code == 405
    response = auth_client.post("/auth/logout/")
    assertRedirects(response, "/")
    response = auth_client.get("/")
    assert not response.context["user"].is_authenticated
    assertContains(response, "Войти")


def test_navigation_for_guest_and_staff(client, make_user):
    response = client.get("/")
    assertContains(response, 'href="/auth/register/"')
    assertNotContains(response, "Админка")
    assertNotContains(response, 'href="/notes/"')
    client.force_login(make_user("boss", is_staff=True))
    response = client.get("/")
    assertContains(response, "Админка")
    assertContains(response, 'href="/notes/"')


# --- профиль -----------------------------------------------------------

@pytest.mark.parametrize("url", ["/auth/profile/", "/auth/profile/edit/",
                                 "/auth/password/change/"])
def test_profile_pages_require_login(client, db, url):
    response = client.get(url)
    assertRedirects(response, f"/auth/login/?next={url}")


def test_profile_shows_own_data(auth_client, user, note, draft_note):
    response = auth_client.get("/auth/profile/")
    assert response.status_code == 200
    assertTemplateUsed(response, "travelers/profile.html")
    assert response.context["traveler"] == user
    assert response.context["notes_total"] == 2
    assert response.context["active_total"] == 1
    assertContains(response, "olga")


def test_edit_own_profile(auth_client, user):
    response = auth_client.post("/auth/profile/edit/", {
        "name": "Ольга  Ветрова-Озёрная",
        "email": "olga.new@example.com",
        "username": "hacker",
    })
    assertRedirects(response, "/auth/profile/")
    user = Traveler.objects.get(pk=user.pk)
    assert user.name == "Ольга Ветрова-Озёрная"
    assert user.email == "olga.new@example.com"
    # логин в форме профиля не меняется
    assert user.username == "olga"


def test_profile_is_always_current_user(auth_client, user, another_user):
    """Профиль не принимает id: изменить чужой профиль нельзя."""
    response = auth_client.post("/auth/profile/edit/", {
        "name": "Новое имя", "email": "new@example.com",
        "pk": another_user.pk,
    })
    assertRedirects(response, "/auth/profile/")
    another_user.refresh_from_db()
    assert another_user.name == "Павел Орлов"
    user.refresh_from_db()
    assert user.name == "Новое имя"


def test_cannot_take_foreign_email(auth_client, another_user):
    response = auth_client.post("/auth/profile/edit/", {
        "name": "Ольга", "email": "PAVEL@example.com",
    })
    assert response.context["form"].has_error("email")


# --- пароли ------------------------------------------------------------

def test_password_change(auth_client, user, password):
    response = auth_client.post("/auth/password/change/", {
        "old_password": password,
        "new_password1": NEW_PASSWORD,
        "new_password2": NEW_PASSWORD,
    })
    assertRedirects(response, "/auth/password/change/done/")
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
    # после смены пароля пользователь остаётся на сайте
    assert auth_client.get("/auth/profile/").status_code == 200


def test_password_change_wrong_old_password(auth_client):
    response = auth_client.post("/auth/password/change/", {
        "old_password": "wrong",
        "new_password1": NEW_PASSWORD,
        "new_password2": NEW_PASSWORD,
    })
    assert response.context["form"].has_error("old_password")


def test_password_reset_by_email(client, user, mailoutbox):
    """mailoutbox - фикстура pytest-django со списком отправленных писем."""
    response = client.post("/auth/password/reset/",
                           {"email": "olga@example.com"})
    assertRedirects(response, "/auth/password/reset/done/")
    assert len(mailoutbox) == 1
    letter = mailoutbox[0]
    assert letter.to == ["olga@example.com"]
    assert "Восстановление пароля" in letter.subject
    link = re.search(r"http://testserver(\S+)", letter.body).group(1)

    # первая ссылка переадресует на адрес с set-password
    response = client.get(link, follow=True)
    assert response.context["validlink"]
    response = client.post(response.request["PATH_INFO"], {
        "new_password1": NEW_PASSWORD,
        "new_password2": NEW_PASSWORD,
    })
    assertRedirects(response, "/auth/password/reset/complete/")
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
    # повторно ссылка уже не действует
    response = client.get(link, follow=True)
    assert not response.context["validlink"]


def test_unknown_email_sends_nothing(client, db, mailoutbox):
    response = client.post("/auth/password/reset/",
                           {"email": "nobody@example.com"})
    assertRedirects(response, "/auth/password/reset/done/")
    assert mailoutbox == []


def test_letter_is_saved_to_file(client, user, settings, tmp_path):
    settings.EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
    settings.EMAIL_FILE_PATH = tmp_path
    client.post("/auth/password/reset/", {"email": "olga@example.com"})
    files = list(tmp_path.iterdir())
    assert len(files) == 1
    assert "/auth/password/reset/" in files[0].read_text(encoding="utf-8")
