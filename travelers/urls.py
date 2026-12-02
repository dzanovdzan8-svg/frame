from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views
from .forms import LoginForm

app_name = "travelers"

urlpatterns = [
    # вход и выход: стандартные LoginView и LogoutView
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="travelers/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    # регистрация и профиль
    path("register/", views.RegisterView.as_view(), name="register"),
    path(
        "register/done/",
        views.RegisterDoneView.as_view(),
        name="register_done",
    ),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path(
        "profile/edit/",
        views.ProfileUpdateView.as_view(),
        name="profile_edit",
    ),
    # смена пароля (пользователь знает старый пароль)
    path(
        "password/change/",
        auth_views.PasswordChangeView.as_view(
            template_name="travelers/password_change_form.html",
            success_url=reverse_lazy("travelers:password_change_done"),
        ),
        name="password_change",
    ),
    path(
        "password/change/done/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="travelers/password_change_done.html",
        ),
        name="password_change_done",
    ),
    # восстановление забытого пароля по ссылке из письма
    path(
        "password/reset/",
        auth_views.PasswordResetView.as_view(
            template_name="travelers/password_reset_form.html",
            email_template_name="travelers/emails/password_reset_email.txt",
            subject_template_name=(
                "travelers/emails/password_reset_subject.txt"
            ),
            success_url=reverse_lazy("travelers:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password/reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="travelers/password_reset_done.html",
        ),
        name="password_reset_done",
    ),
    path(
        "password/reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="travelers/password_reset_confirm.html",
            success_url=reverse_lazy("travelers:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "password/reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="travelers/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),
]
