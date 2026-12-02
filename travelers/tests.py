"""ПР14: пользователи, вход, регистрация, пароли и права доступа."""
import re
import shutil
import tempfile
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser, Group
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings

from notes.models import Note
from travelnotes.testing import (
    TEST_PASSWORD,
    fixture_user,
    make_moderator,
    make_organizer,
    make_user,
)

from .models import Traveler

NEW_PASSWORD = "Baikal-2026-new"


class TravelerModelTests(TestCase):
    fixtures = ["travelnotes"]

    def test_custom_user_model(self):
        self.assertEqual(settings.AUTH_USER_MODEL, "travelers.Traveler")
        self.assertIs(get_user_model(), Traveler)
        self.assertTrue(issubclass(Traveler, AbstractUser))

    def test_old_travelers_kept_after_migration(self):
        anna = fixture_user(1)
        self.assertEqual(anna.username, "anna")
        self.assertEqual(anna.name, "Анна Смирнова")
        # пароль ещё не задан: войти нельзя, пока его не установят
        self.assertFalse(anna.has_usable_password())
        self.assertEqual(anna.notes.count(), 4)

    def test_password_is_hashed(self):
        user = make_user("olga")
        self.assertNotEqual(user.password, TEST_PASSWORD)
        self.assertTrue(user.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(user.check_password(TEST_PASSWORD))


class RegistrationTests(TestCase):
    fixtures = ["travelnotes"]

    def post(self, **changes):
        data = {
            "username": "olga",
            "name": "Ольга Ветрова",
            "email": "Olga@Example.com",
            "password1": NEW_PASSWORD,
            "password2": NEW_PASSWORD,
        }
        data.update(changes)
        return self.client.post("/auth/register/", data)

    def test_register_page(self):
        response = self.client.get("/auth/register/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "travelers/register.html")
        for field in ("username", "name", "email", "password1", "password2"):
            self.assertIn(field, response.context["form"].fields)

    def test_successful_registration(self):
        response = self.post()
        self.assertRedirects(response, "/auth/register/done/")
        user = Traveler.objects.get(username="olga")
        self.assertEqual(user.email, "olga@example.com")
        self.assertTrue(user.check_password(NEW_PASSWORD))
        self.assertFalse(user.is_staff)
        response = self.client.get("/auth/register/done/")
        self.assertContains(response, "Регистрация завершена")

    def test_duplicate_login_and_email(self):
        response = self.post(username="anna", email="ANNA@example.com")
        form = response.context["form"]
        self.assertTrue(form.has_error("username"))
        self.assertTrue(form.has_error("email"))
        self.assertContains(response, "уже зарегистрирован")

    def test_password_mismatch_and_weak_password(self):
        response = self.post(password2="other-password-1")
        self.assertTrue(response.context["form"].has_error("password2"))
        response = self.post(password1="12345", password2="12345")
        self.assertTrue(response.context["form"].has_error("password2"))
        self.assertFalse(Traveler.objects.filter(username="olga").exists())


class LoginLogoutTests(TestCase):
    fixtures = ["travelnotes"]

    def setUp(self):
        self.user = make_user("olga", name="Ольга Ветрова")

    def test_login_page_and_success(self):
        response = self.client.get("/auth/login/")
        self.assertTemplateUsed(response, "travelers/login.html")
        self.assertContains(response, "Забыли пароль?")
        response = self.client.post(
            "/auth/login/",
            {"username": "olga", "password": TEST_PASSWORD},
            follow=True,
        )
        self.assertRedirects(response, "/")
        self.assertTrue(response.context["user"].is_authenticated)
        self.assertContains(response, "Ольга Ветрова")
        self.assertContains(response, "Выйти")
        self.assertNotContains(response, "Регистрация</a>")

    def test_wrong_password(self):
        response = self.client.post(
            "/auth/login/", {"username": "olga", "password": "wrong"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["user"].is_authenticated)
        self.assertTrue(response.context["form"].non_field_errors())

    def test_login_redirects_to_next(self):
        response = self.client.get("/notes/")
        self.assertRedirects(response, "/auth/login/?next=/notes/")
        response = self.client.post(
            "/auth/login/?next=/notes/",
            {"username": "olga", "password": TEST_PASSWORD,
             "next": "/notes/"},
        )
        self.assertRedirects(response, "/notes/")

    def test_logout_only_by_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/auth/logout/").status_code, 405)
        response = self.client.post("/auth/logout/")
        self.assertRedirects(response, "/")
        response = self.client.get("/")
        self.assertFalse(response.context["user"].is_authenticated)
        self.assertContains(response, "Войти")

    def test_navigation_for_guest_and_staff(self):
        response = self.client.get("/")
        self.assertContains(response, 'href="/auth/register/"')
        self.assertNotContains(response, "Админка")
        self.assertNotContains(response, 'href="/notes/"')
        staff = make_user("boss", is_staff=True)
        self.client.force_login(staff)
        response = self.client.get("/")
        self.assertContains(response, "Админка")
        self.assertContains(response, 'href="/notes/"')


class ProfileTests(TestCase):
    fixtures = ["travelnotes"]

    def setUp(self):
        self.anna = fixture_user(1)
        self.client.force_login(self.anna)

    def test_profile_requires_login(self):
        self.client.logout()
        response = self.client.get("/auth/profile/")
        self.assertRedirects(response, "/auth/login/?next=/auth/profile/")

    def test_profile_shows_own_data(self):
        response = self.client.get("/auth/profile/")
        self.assertContains(response, "anna")
        self.assertContains(response, "Анна Смирнова")
        self.assertEqual(response.context["notes_total"], 4)
        self.assertEqual(response.context["active_total"], 3)

    def test_edit_profile_name_and_email_only(self):
        response = self.client.post("/auth/profile/edit/", {
            "name": "Анна  Смирнова-Байкальская",
            "email": "anna.new@example.com",
            "username": "hacker",
        })
        self.assertRedirects(response, "/auth/profile/")
        self.anna.refresh_from_db()
        self.assertEqual(self.anna.name, "Анна Смирнова-Байкальская")
        self.assertEqual(self.anna.email, "anna.new@example.com")
        self.assertEqual(self.anna.username, "anna")

    def test_cannot_take_foreign_email(self):
        response = self.client.post("/auth/profile/edit/", {
            "name": "Анна", "email": "IVAN@example.com",
        })
        self.assertTrue(response.context["form"].has_error("email"))


class PasswordTests(TestCase):
    fixtures = ["travelnotes"]

    def setUp(self):
        self.user = make_user("olga")

    def test_password_change(self):
        self.client.force_login(self.user)
        response = self.client.post("/auth/password/change/", {
            "old_password": TEST_PASSWORD,
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        })
        self.assertRedirects(response, "/auth/password/change/done/")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        # после смены пароля пользователь остаётся на сайте
        response = self.client.get("/auth/profile/")
        self.assertEqual(response.status_code, 200)

    def test_password_change_wrong_old_password(self):
        self.client.force_login(self.user)
        response = self.client.post("/auth/password/change/", {
            "old_password": "wrong",
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        })
        self.assertTrue(response.context["form"].has_error("old_password"))

    def test_password_reset_by_email(self):
        response = self.client.post(
            "/auth/password/reset/", {"email": "olga@example.com"}
        )
        self.assertRedirects(response, "/auth/password/reset/done/")
        self.assertEqual(len(mail.outbox), 1)
        letter = mail.outbox[0]
        self.assertEqual(letter.to, ["olga@example.com"])
        self.assertIn("Восстановление пароля", letter.subject)
        link = re.search(r"http://testserver(\S+)", letter.body).group(1)

        # первая ссылка переадресует на адрес с set-password
        response = self.client.get(link, follow=True)
        self.assertTrue(response.context["validlink"])
        response = self.client.post(response.request["PATH_INFO"], {
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        })
        self.assertRedirects(response, "/auth/password/reset/complete/")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))

        # повторно ссылка уже не действует
        response = self.client.get(link, follow=True)
        self.assertFalse(response.context["validlink"])

    def test_unknown_email_sends_nothing(self):
        response = self.client.post(
            "/auth/password/reset/", {"email": "nobody@example.com"}
        )
        self.assertRedirects(response, "/auth/password/reset/done/")
        self.assertEqual(len(mail.outbox), 0)

    def test_letter_is_saved_to_file(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        backend = "django.core.mail.backends.filebased.EmailBackend"
        with override_settings(EMAIL_BACKEND=backend,
                               EMAIL_FILE_PATH=folder):
            self.client.post(
                "/auth/password/reset/", {"email": "olga@example.com"}
            )
        files = list(Path(folder).iterdir())
        self.assertEqual(len(files), 1)
        self.assertIn("/auth/password/reset/",
                      files[0].read_text(encoding="utf-8"))


class NoteAccessTests(TestCase):
    """Заметки: свои - полный доступ, чужие - 404, модератор - просмотр."""

    fixtures = ["travelnotes"]

    def setUp(self):
        self.ivan = fixture_user(2)

    def test_guest_is_sent_to_login(self):
        for url in ("/notes/", "/notes/1/", "/notes/create/",
                    "/notes/1/edit/", "/notes/1/delete/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(
                    response, f"/auth/login/?next={url}",
                    fetch_redirect_response=False,
                )
        response = self.client.post("/notes/1/archive/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Note.objects.get(pk=1).status, "active")

    def test_list_shows_only_own_notes(self):
        self.client.force_login(self.ivan)
        response = self.client.get("/notes/", {"status": "all"})
        self.assertEqual(response.context["total"], 3)
        self.assertContains(response, "Мои заметки")
        self.assertNotIn("traveler", response.context["form"].fields)

    def test_foreign_note_is_404(self):
        self.client.force_login(self.ivan)
        for url in ("/notes/1/", "/notes/1/edit/", "/notes/1/delete/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(
            self.client.post("/notes/1/archive/").status_code, 404
        )
        self.assertEqual(
            self.client.post("/notes/1/delete/").status_code, 404
        )
        self.assertTrue(Note.objects.filter(pk=1, status="active").exists())

    def test_moderator_sees_all_but_cannot_edit(self):
        moderator = make_moderator()
        self.assertTrue(moderator.has_perm("notes.view_all_notes"))
        self.client.force_login(moderator)
        response = self.client.get("/notes/", {"status": "all"})
        self.assertEqual(response.context["total"], 7)
        self.assertContains(response, "Заметки всех путешественников")
        response = self.client.get("/notes/1/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "доступен только просмотр")
        self.assertNotContains(response, 'href="/notes/1/edit/"')
        self.assertEqual(self.client.get("/notes/1/edit/").status_code, 404)

    def test_owner_sees_edit_buttons(self):
        self.client.force_login(fixture_user(1))
        response = self.client.get("/notes/1/")
        self.assertContains(response, 'href="/notes/1/edit/"')

    def test_navigation_counter_is_personal(self):
        self.client.force_login(self.ivan)
        response = self.client.get("/")
        self.assertEqual(response.context["nav_active_notes_count"], 3)


class TripPermissionTests(TestCase):
    fixtures = ["travelnotes"]

    def test_guest_redirected_to_login(self):
        response = self.client.get("/trips/create/")
        self.assertRedirects(
            response, "/auth/login/?next=/trips/create/",
            fetch_redirect_response=False,
        )

    def test_user_without_permission_gets_403(self):
        self.client.force_login(fixture_user(1))
        for url in ("/trips/create/",
                    "/trips/baikal-nedelya-na-beregu/edit/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 403)
                self.assertTemplateUsed(response, "403.html")
        response = self.client.get("/trips/")
        self.assertNotContains(response, "+ Новая поездка")
        self.assertFalse(response.context["can_manage_trips"])
        self.assertNotContains(response, 'href="/trips/create/"')

    def test_organizer_can_create(self):
        organizer = make_organizer()
        self.assertTrue(organizer.has_perm("trips.add_trip"))
        self.assertFalse(organizer.has_perm("trips.delete_trip"))
        self.client.force_login(organizer)
        # переменная собственного контекстного процессора
        response = self.client.get("/")
        self.assertTrue(response.context["can_manage_trips"])
        self.assertContains(response, 'href="/trips/create/"')
        self.assertEqual(self.client.get("/trips/create/").status_code, 200)
        response = self.client.get("/trips/")
        self.assertContains(response, "+ Новая поездка")


class GroupsTests(TestCase):
    def test_setup_groups_is_idempotent(self):
        out = StringIO()
        call_command("setup_groups", stdout=out)
        call_command("setup_groups", stdout=out)
        self.assertEqual(Group.objects.count(), 2)
        moderators = Group.objects.get(name="Модераторы заметок")
        self.assertEqual(
            set(moderators.permissions.values_list("codename", flat=True)),
            {"view_note", "view_all_notes"},
        )
        self.assertIn("обновлена", out.getvalue())


class TravelerAdminTests(TestCase):
    fixtures = ["travelnotes"]

    def setUp(self):
        admin = get_user_model().objects.create_superuser(
            "admin", "admin@example.com", TEST_PASSWORD, name="Админ"
        )
        self.client.force_login(admin)

    def test_user_admin_pages(self):
        response = self.client.get("/admin/travelers/traveler/")
        self.assertContains(response, "Анна Смирнова")
        self.assertContains(response, "Всего заметок")
        response = self.client.get("/admin/travelers/traveler/add/")
        self.assertContains(response, 'name="password1"')
        self.assertContains(response, 'name="name"')
        response = self.client.get("/admin/travelers/traveler/1/change/")
        self.assertContains(response, "Дошли до мыса Бурхан")
        self.assertEqual(
            self.client.get("/admin/auth/group/").status_code, 200
        )
