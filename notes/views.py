from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Max, Min, Q, Sum
from django.shortcuts import get_object_or_404, render

from travelers.models import Traveler
from travelnotes.query_utils import (
    TRIP_DURATION,
    parse_date,
    parse_positive_int,
    text_search,
)
from trips.models import Trip

from .models import Note

NOTES_PER_PAGE = 5

# Фильтр по статусу: ключ параметра -> (подпись, условие)
STATUSES = {
    "active": ("Активные", Q(is_archived=False)),
    "archived": ("Архивные", Q(is_archived=True)),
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
    status = request.GET.get("status", "active")
    if status not in STATUSES:
        status = "active"
    sort = request.GET.get("sort", "date")
    if sort not in NOTE_SORTING:
        sort = "date"
    query = request.GET.get("q", "").strip()
    trip_id = parse_positive_int(request.GET.get("trip"))
    traveler_id = parse_positive_int(request.GET.get("traveler"))
    raw_date = request.GET.get("date", "")
    note_date = parse_date(raw_date)
    errors = []
    if raw_date and note_date is None:
        errors.append("Неверный формат даты, фильтр по дате не применён.")

    notes_qs = Note.objects.filter(STATUSES[status][1])
    if trip_id:
        notes_qs = notes_qs.filter(trip_id=trip_id)
    if traveler_id:
        notes_qs = notes_qs.filter(traveler_id=traveler_id)
    if note_date:
        notes_qs = notes_qs.filter(note_date=note_date)
    if query:
        notes_qs = notes_qs.filter(
            text_search(query, "text", "trip__title")
        )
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
            "is_archived",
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
            "page_obj": page_obj,
            "notes": page_obj.object_list,
            "total": paginator.count,
            "status": status,
            "statuses": STATUSES,
            "sort": sort,
            "sort_options": NOTE_SORTING,
            "query": query,
            "raw_date": raw_date,
            "trip_id": trip_id,
            "traveler_id": traveler_id,
            "trips": Trip.objects.only("id", "title").order_by("title"),
            "travelers": Traveler.objects.only("id", "name"),
            "errors": errors,
        },
    )


def note_detail(request, note_id):
    note = get_object_or_404(
        Note.objects.select_related("trip", "traveler"), pk=note_id
    )
    return render(request, "notes/note_detail.html", {"note": note})


def statistics(request):
    summary = Trip.objects.aggregate(
        trips_count=Count("id"),
        min_duration=Min(TRIP_DURATION),
        max_duration=Max(TRIP_DURATION),
        avg_duration=Avg(TRIP_DURATION),
    )
    if summary["trips_count"]:
        # к разности дат добавляем день начала поездки
        summary["min_days"] = summary["min_duration"].days + 1
        summary["max_days"] = summary["max_duration"].days + 1
        summary["avg_days"] = round(
            summary["avg_duration"].total_seconds() / 86400 + 1, 1
        )

    active_notes = Count("notes", filter=Q(notes__is_archived=False))
    trip_stats = Trip.objects.annotate(notes_count=active_notes).order_by(
        "-notes_count", "title"
    )
    traveler_stats = Traveler.objects.annotate(
        notes_count=active_notes
    ).order_by("-notes_count", "name")
    country_stats = list(
        Trip.objects.values("country")
        .annotate(trips_count=Count("id"), duration=Sum(TRIP_DURATION))
        .order_by("-trips_count", "country")
    )
    for row in country_stats:
        row["total_days"] = row["duration"].days + row["trips_count"]

    busy_trips = trip_stats.filter(notes_count__gt=1)
    latest_notes = (
        Note.objects.filter(is_archived=False)
        .select_related("trip")
        .order_by("-note_date", "-id")[:3]
    )

    return render(
        request,
        "notes/statistics.html",
        {
            "summary": summary,
            "notes_count": Note.objects.filter(is_archived=False).count(),
            "archived_count": Note.objects.filter(is_archived=True).count(),
            "trip_stats": trip_stats,
            "traveler_stats": traveler_stats,
            "country_stats": country_stats,
            "busy_trips": busy_trips,
            "latest_notes": latest_notes,
        },
    )
