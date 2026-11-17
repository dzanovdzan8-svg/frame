from datetime import date, timedelta

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, render

from notes.models import Note
from travelnotes.query_utils import (
    TRIP_DURATION,
    parse_date,
    parse_positive_int,
    text_search,
)

from .models import Trip

# Допустимые значения параметра sort -> поля для order_by()
TRIP_SORTING = {
    "start": ("Сначала ранние", ["start_date", "id"]),
    "-start": ("Сначала поздние", ["-start_date", "-id"]),
    "title": ("По названию", ["title"]),
    "-duration": ("Сначала длинные", ["-duration", "title"]),
    "-notes": ("По числу заметок", ["-notes_count", "title"]),
}


def trips(request):
    country = request.GET.get("country", "").strip()
    query = request.GET.get("q", "").strip()
    min_days = parse_positive_int(request.GET.get("min_days"), 1)
    sort = request.GET.get("sort", "start")
    if sort not in TRIP_SORTING:
        sort = "start"

    trips_qs = Trip.objects.annotate(
        duration=TRIP_DURATION,
        notes_count=Count("notes", filter=Q(notes__is_archived=False)),
    )
    if country:
        trips_qs = trips_qs.filter(country=country)
    if min_days > 1:
        trips_qs = trips_qs.filter(
            duration__gte=timedelta(days=min_days - 1)
        )
    if query:
        trips_qs = trips_qs.filter(text_search(query, "title", "country"))
    trips_qs = trips_qs.order_by(*TRIP_SORTING[sort][1])

    countries = (
        Trip.objects.order_by("country")
        .values_list("country", flat=True)
        .distinct()
    )

    return render(
        request,
        "trips/trip_list.html",
        {
            "trips": trips_qs,
            "countries": countries,
            "selected_country": country,
            "min_days": min_days,
            "query": query,
            "sort": sort,
            "sort_options": TRIP_SORTING,
        },
    )


def trip_detail(request, trip_id):
    trip = get_object_or_404(Trip, pk=trip_id)
    trip_notes = trip.notes.select_related("traveler").order_by(
        "note_date", "id"
    )
    today_free = not trip.notes.filter(
        note_date=date.today(), is_archived=False
    ).exists()
    return render(
        request,
        "trips/trip_detail.html",
        {
            "trip": trip,
            "trip_notes": trip_notes,
            "today_free": today_free,
        },
    )


def available_trips(request):
    raw_date = request.GET.get("date", "")
    note_date = parse_date(raw_date)
    trips_qs = Trip.objects.none()
    error = ""

    if raw_date and note_date is None:
        error = "Неверный формат даты."
    elif note_date:
        busy_trip_ids = Note.objects.filter(
            note_date=note_date, is_archived=False
        ).values("trip_id")
        trips_qs = (
            Trip.objects.filter(
                start_date__lte=note_date, end_date__gte=note_date
            )
            .exclude(pk__in=busy_trip_ids)
            .order_by("title")
        )

    return render(
        request,
        "trips/available.html",
        {
            "trips": trips_qs,
            "raw_date": raw_date,
            "note_date": note_date,
            "error": error,
        },
    )
