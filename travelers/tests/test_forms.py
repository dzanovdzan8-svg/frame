"""Формы регистрации, входа и профиля."""
import pytest

from travelers.forms import LoginForm, ProfileForm, RegisterForm

NEW_PASSWORD = "Baikal-2026-new"


@pytest.fixture
def register_data():
    return {
        "username": "nina",
        "name": "Нина Белова",
        "email": "Nina@Example.com",
        "password1": NEW_PASSWORD,
        "password2": NEW_PASSWORD,
    }


def test_register_form_valid(db, register_data):
    form = RegisterForm(register_data)
    assert form.is_valid(), form.errors
    user = form.save()
    # адрес почты приводится к нижнему регистру, пароль - хешируется
    assert user.email == "nina@example.com"
    assert user.check_password(NEW_PASSWORD)


def test_register_form_fields(db):
    fields = RegisterForm().fields
    assert list(fields) == [
        "username", "name", "email", "password1", "password2",
    ]
    assert fields["email"].required


def test_existing_username_is_rejected(user, register_data):
    form = RegisterForm({**register_data, "username": "olga"})
    assert not form.is_valid()
    assert "username" in form.errors


def test_existing_email_in_other_case_is_rejected(user, register_data):
    form = RegisterForm({**register_data, "email": "OLGA@example.com"})
    assert not form.is_valid()
    assert "уже зарегистрирован" in form.errors["email"][0]


@pytest.mark.parametrize(
    "password1, password2",
    [
        (NEW_PASSWORD, "other-password-1"),  # не совпадают
        ("12345", "12345"),  # слишком простой
    ],
)
def test_bad_passwords_are_rejected(db, register_data, password1,
                                    password2):
    form = RegisterForm(
        {**register_data, "password1": password1, "password2": password2}
    )
    assert not form.is_valid()
    assert "password2" in form.errors


def test_login_form_labels(db):
    form = LoginForm()
    assert form.fields["username"].label == "Логин"
    assert form.fields["password"].label == "Пароль"


def test_login_form_checks_password(user, password, rf):
    request = rf.post("/auth/login/")
    good = LoginForm(request, {"username": "olga", "password": password})
    assert good.is_valid()
    assert good.get_user() == user
    bad = LoginForm(request, {"username": "olga", "password": "wrong"})
    assert not bad.is_valid()


def test_profile_form_edits_only_name_and_email(user):
    form = ProfileForm(
        {"name": "Ольга  Ветрова-Озёрная", "email": "olga.new@example.com",
         "username": "hacker"},
        instance=user,
    )
    assert list(form.fields) == ["name", "email"]
    assert form.is_valid(), form.errors
    form.save()
    user.refresh_from_db()
    assert user.name == "Ольга Ветрова-Озёрная"
    assert user.username == "olga"


def test_profile_form_rejects_foreign_email(user, another_user):
    form = ProfileForm(
        {"name": "Ольга", "email": "PAVEL@example.com"}, instance=user
    )
    assert not form.is_valid()
    assert "email" in form.errors


def test_profile_form_keeps_own_email(user):
    form = ProfileForm(
        {"name": "Ольга", "email": "Olga@example.com"}, instance=user
    )
    assert form.is_valid(), form.errors
