from django.contrib import admin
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
class TravelerAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "email", "notes_total")
    list_display_links = ("name",)
    search_fields = ("name", "email")
    ordering = ("name",)
    inlines = (NoteInline,)
    list_per_page = 20

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            notes_total_count=Count("notes")
        )

    @admin.display(description="всего заметок",
                   ordering="notes_total_count")
    def notes_total(self, obj):
        return obj.notes_total_count
