from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Max, Min, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from travelers.models import Traveler
from travelnotes.query_utils import (
    parse_date,
    parse_positive_int,
    text_search,
)
from trips.models import Trip

from .forms import NoteFilterForm, NoteForm
from .models import Note

NOTES_PER_PAGE = 5

# Фильтр по статусу: ключ параметра -> (подпись, условие)
STATUSES = {
    "active": ("Активные", Q(status=Note.Status.ACTIVE)),
    "draft": ("Черновики", Q(status=Note.Status.DRAFT)),
    "archived": ("Архивные", Q(status=Note.Status.ARCHIVED)),
    "all": ("Все", Q()),
}

# Допустимые значения параметра sort -> поля для order_by()
NOTE_SORTING = {
    "date": ("Дата ↑", ["note_date", "id"]),
    "-date": ("Дата ↓", ["-note_date", "-id"]),
    "trip": ("Поездка", ["trip__title", "note_date"]),
    "author": ("Автор", ["traveler__name", "note_date"]),
}


def notes(request):
    # форма заполняется GET-параметрами; некорректные значения
    # превращаются в ошибки формы, а не в исключения
    form = NoteFilterForm(request.GET or None)
    filters = form.cleaned_data if form.is_valid() else {}
    status = filters.get("status") or "active"
    sort = filters.get("sort") or "date"

    notes_qs = Note.objects.filter(STATUSES[status][1])
    if filters.get("trip"):
        notes_qs = notes_qs.filter(trip=filters["trip"])
    if filters.get("traveler"):
        notes_qs = notes_qs.filter(traveler=filters["traveler"])
    if filters.get("date_from"):
        notes_qs = notes_qs.filter(note_date__gte=filters["date_from"])
    if filters.get("date_to"):
        notes_qs = notes_qs.filter(note_date__lte=filters["date_to"])
    if filters.get("q"):
        notes_qs = notes_qs.filter(
            text_search(filters["q"], "text", "trip__title")
        )
    # values() возвращает словари с нужными полями; данные поездки и
    # автора берутся через JOIN, поэтому select_related() не нужен
    notes_qs = (
        notes_qs.order_by(*NOTE_SORTING[sort][1])
        .annotate(
            trip_title=F("trip__title"),
            traveler_name=F("traveler__name"),
        )
        .values(
            "id",
            "note_date",
            "text",
            "status",
            "trip_title",
            "traveler_name",
        )
    )

    paginator = Paginator(notes_qs, NOTES_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "notes/note_list.html",
        {
            "form": form,
            "page_obj": page_obj,
            "notes": page_obj.object_list,
            "total": paginator.count,
            "status": status,
            "statuses": STATUSES,
        },
    )


def note_detail(request, note_id):
    note = get_object_or_404(Note.objects.with_related(), pk=note_id)
    return render(request, "notes/note_detail.html", {"note": note})


def note_create(request):
    initial = {}
    trip_id = parse_positive_int(request.GET.get("trip"))
    if trip_id:
        initial["trip"] = trip_id
    note_date = parse_date(request.GET.get("date"))
    if note_date:
        initial["note_date"] = note_date

    form = NoteForm(request.POST or None, initial=initial)
    if form.is_valid():
        note = form.save()
        messages.success(request, f"Заметка №{note.pk} сохранена.")
        return redirect("notes:detail", note_id=note.pk)
    return render(
        request, "notes/note_form.html", {"form": form, "is_edit": False}
    )


def note_edit(request, note_id):
    note = get_object_or_404(Note, pk=note_id)
    form = NoteForm(request.POST or None, instance=note)
    if form.is_valid():
        form.save()
        messages.success(request, f"Заметка №{note.pk} изменена.")
        return redirect("notes:detail", note_id=note.pk)
    return render(
        request,
        "notes/note_form.html",
        {"form": form, "is_edit": True, "note": note},
    )


@require_POST
def note_archive(request, note_id):
    note = get_object_or_404(Note, pk=note_id)
    if note.status == Note.Status.ARCHIVED:
        messages.info(request, "Заметка уже в архиве.")
    else:
        note.archive()
        messages.success(
            request,
            f"Заметка №{note.pk} перенесена в архив, "
            f"день {note.note_date:%d.%m.%Y} свободен.",
        )
    return redirect("notes:detail", note_id=note.pk)


def note_delete(request, note_id):
    note = get_object_or_404(Note.objects.with_related(), pk=note_id)
    if request.method == "POST":
        note.delete()
        messages.success(request, f"Заметка №{note_id} удалена.")
        return redirect("notes:list")
    return render(request, "notes/note_confirm_delete.html", {"note": note})


def statistics(request):
    summary = Trip.objects.aggregate(
        trips_count=Count("id"),
        min_days=Min("duration_days"),
        max_days=Max("duration_days"),
        avg_days=Avg("duration_days"),
    )
    if summary["avg_days"] is not None:
        summary["avg_days"] = round(summary["avg_days"], 1)

    status_counts = Note.objects.aggregate(
        active=Count("id", filter=Q(status=Note.Status.ACTIVE)),
        draft=Count("id", filter=Q(status=Note.Status.DRAFT)),
        archived=Count("id", filter=Q(status=Note.Status.ARCHIVED)),
    )

    active_notes = Count(
        "notes", filter=Q(notes__status=Note.Status.ACTIVE)
    )
    trip_stats = Trip.objects.annotate(notes_count=active_notes).order_by(
        "-notes_count", "title"
    )
    traveler_stats = Traveler.objects.annotate(
        notes_count=active_notes
    ).order_by("-notes_count", "name")
    country_stats = (
        Trip.objects.values("country")
        .annotate(trips_count=Count("id"), total_days=Sum("duration_days"))
        .order_by("-trips_count", "country")
    )
    busy_trips = trip_stats.filter(notes_count__gt=1)
    latest_notes = (
        Note.objects.active()
        .select_related("trip")
        .order_by("-note_date", "-id")[:3]
    )

    return render(
        request,
        "notes/statistics.html",
        {
            "summary": summary,
            "status_counts": status_counts,
            "notes_count": status_counts["active"],
            "archived_count": status_counts["archived"],
            "trip_stats": trip_stats,
            "traveler_stats": traveler_stats,
            "country_stats": country_stats,
            "busy_trips": busy_trips,
            "latest_notes": latest_notes,
        },
    )
