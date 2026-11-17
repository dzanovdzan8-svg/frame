from datetime import date

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from notes.models import Note
from travelnotes.query_utils import parse_positive_int, text_search

from .forms import AvailableDateForm, TripForm
from .models import Trip

# Допустимые значения параметра sort -> поля для order_by()
TRIP_SORTING = {
    "start": ("Сначала ранние", ["start_date", "id"]),
    "-start": ("Сначала поздние", ["-start_date", "-id"]),
    "title": ("По названию", ["title"]),
    "-duration": ("Сначала длинные", ["-duration_days", "title"]),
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
        notes_count=Count(
            "notes", filter=Q(notes__status=Note.Status.ACTIVE)
        ),
    )
    if country:
        trips_qs = trips_qs.filter(country=country)
    if min_days > 1:
        trips_qs = trips_qs.filter(duration_days__gte=min_days)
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


def trip_detail(request, slug):
    trip = get_object_or_404(Trip, slug=slug)
    trip_notes = trip.notes.select_related("traveler").order_by(
        "note_date", "id"
    )
    today_free = not trip.notes.active().on_date(date.today()).exists()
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
    form = AvailableDateForm(request.GET or None)
    trips_qs = Trip.objects.none()
    note_date = None

    if form.is_valid():
        note_date = form.cleaned_data["date"]
        # день занимают только активные заметки:
        # черновики и архивные заметки его не блокируют
        busy_trip_ids = (
            Note.objects.active().on_date(note_date).values("trip_id")
        )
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
        {"form": form, "trips": trips_qs, "note_date": note_date},
    )


def trip_create(request):
    form = TripForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        trip = form.save()
        messages.success(request, f"Поездка «{trip}» добавлена.")
        return redirect(trip)
    return render(
        request, "trips/trip_form.html", {"form": form, "is_edit": False}
    )


def trip_edit(request, slug):
    trip = get_object_or_404(Trip, slug=slug)
    form = TripForm(
        request.POST or None, request.FILES or None, instance=trip
    )
    if form.is_valid():
        form.save()
        messages.success(request, f"Поездка «{trip}» изменена.")
        return redirect(trip)
    return render(
        request,
        "trips/trip_form.html",
        {"form": form, "is_edit": True, "trip": trip},
    )
