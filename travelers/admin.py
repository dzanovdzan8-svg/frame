from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.db.models import Count

from notes.models import Note

from .models import Traveler


class NoteInline(admin.TabularInline):
    """Заметки автора в карточке путешественника."""

    model = Note
    fields = ("trip", "note_date", "status", "text")
    extra = 0
    show_change_link = True
    autocomplete_fields = ("trip",)


@admin.register(Traveler)
class TravelerAdmin(UserAdmin):
    """Путешественники - пользователи сайта (стандартный UserAdmin)."""

    list_display = (
        "id",
        "username",
        "name",
        "email",
        "notes_total",
        "is_staff",
        "is_active",
    )
    list_display_links = ("id", "username")
    list_filter = ("is_staff", "is_superuser", "is_active", "groups")
    search_fields = ("username", "name", "email")
    ordering = ("name",)
    inlines = (NoteInline,)
    list_per_page = 20

    # к стандартным разделам (логин и пароль, личные данные, права,
    # важные даты) добавлено имя для отображения
    fieldsets = UserAdmin.fieldsets + (
        ("Путевые заметки", {"fields": ("name",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Путевые заметки", {"fields": ("name", "email")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            notes_total_count=Count("notes")
        )

    @admin.display(description="всего заметок",
                   ordering="notes_total_count")
    def notes_total(self, obj):
        return obj.notes_total_count
