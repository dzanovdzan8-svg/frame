from django.contrib import admin
from django.db.models import Count, Q

from notes.models import Note

from .models import Trip


class NoteInline(admin.TabularInline):
    """Заметки поездки прямо в карточке поездки."""

    model = Note
    fields = ("note_date", "traveler", "status", "text")
    extra = 0
    show_change_link = True
    autocomplete_fields = ("traveler",)


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "country",
        "start_date",
        "end_date",
        "duration_days",
        "active_notes",
    )
    list_display_links = ("title",)
    search_fields = ("title", "country")
    list_filter = ("country", "start_date")
    ordering = ("start_date",)
    date_hierarchy = "start_date"
    readonly_fields = ("slug", "duration_days")
    fields = (
        "title",
        "slug",
        "country",
        ("start_date", "end_date"),
        "duration_days",
        "image",
    )
    inlines = (NoteInline,)
    list_per_page = 20

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            active_notes_count=Count(
                "notes", filter=Q(notes__status=Note.Status.ACTIVE)
            )
        )

    @admin.display(description="активных заметок",
                   ordering="active_notes_count")
    def active_notes(self, obj):
        return obj.active_notes_count
