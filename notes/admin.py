from django.contrib import admin

from .models import Note


@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "note_date",
        "trip",
        "traveler",
        "status",
        "short_text",
    )
    list_display_links = ("id", "note_date")
    list_editable = ("status",)
    list_filter = ("status", "trip", "traveler", "note_date")
    search_fields = ("text", "trip__title", "traveler__name")
    # поездка и автор берутся в том же запросе, без N+1
    list_select_related = ("trip", "traveler")
    autocomplete_fields = ("trip", "traveler")
    date_hierarchy = "note_date"
    ordering = ("-note_date", "-id")
    empty_value_display = "–"
    actions = ("make_archived", "make_active")
    list_per_page = 20
    # не считать отдельно общее число записей при фильтрации
    show_full_result_count = False

    @admin.display(description="текст")
    def short_text(self, obj):
        if len(obj.text) > 40:
            return obj.text[:40] + "…"
        return obj.text

    @admin.action(description="Перенести в архив")
    def make_archived(self, request, queryset):
        updated = queryset.update(status=Note.Status.ARCHIVED)
        self.message_user(request, f"В архив перенесено заметок: {updated}")

    @admin.action(description="Сделать активными")
    def make_active(self, request, queryset):
        # активной на день поездки может быть только одна заметка,
        # поэтому статус меняется по одной с проверкой занятости
        changed = skipped = 0
        for note in queryset.exclude(status=Note.Status.ACTIVE):
            busy = Note.objects.blocking(
                note.trip_id, note.note_date, exclude_pk=note.pk
            ).exists()
            if busy:
                skipped += 1
                continue
            note.status = Note.Status.ACTIVE
            note.save(update_fields=["status"])
            changed += 1
        self.message_user(
            request,
            f"Сделано активными: {changed}, пропущено (день занят): "
            f"{skipped}",
        )
