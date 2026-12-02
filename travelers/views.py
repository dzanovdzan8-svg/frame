from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    DetailView,
    TemplateView,
    UpdateView,
)

from notes.models import Note
from travelnotes.utils import DataMixin

from .forms import ProfileForm, RegisterForm
from .models import Traveler


class RegisterView(DataMixin, CreateView):
    """Регистрация нового путешественника."""

    model = Traveler
    form_class = RegisterForm
    template_name = "travelers/register.html"
    success_url = reverse_lazy("travelers:register_done")
    title_page = "Регистрация"


class RegisterDoneView(DataMixin, TemplateView):
    """Страница успешной регистрации."""

    template_name = "travelers/register_done.html"
    title_page = "Регистрация завершена"


class ProfileView(LoginRequiredMixin, DataMixin, DetailView):
    """Профиль текущего пользователя."""

    template_name = "travelers/profile.html"
    context_object_name = "traveler"
    title_page = "Профиль"

    def get_object(self, queryset=None):
        # чужой профиль открыть нельзя: объект - всегда текущий пользователь
        return self.request.user

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        my_notes = Note.objects.filter(traveler=self.request.user)
        return self.get_mixin_context(
            context,
            notes_total=my_notes.count(),
            active_total=my_notes.active().count(),
        )


class ProfileUpdateView(LoginRequiredMixin, DataMixin, UpdateView):
    """Редактирование имени и почты текущего пользователя."""

    form_class = ProfileForm
    template_name = "travelers/profile_form.html"
    success_url = reverse_lazy("travelers:profile")
    title_page = "Редактирование профиля"

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Профиль сохранён.")
        return super().form_valid(form)
