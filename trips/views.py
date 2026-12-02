from datetime import date

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import Count, Q
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from notes.models import Note
from travelnotes.query_utils import parse_positive_int, text_search
from travelnotes.utils import DataMixin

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


class TripListView(DataMixin, ListView):
    """Список поездок с поиском, фильтрами и сортировкой."""

    model = Trip
    template_name = "trips/trip_list.html"
    context_object_name = "trips"
    title_page = "Поездки"
    # поездок немного - выводятся на одной странице
    paginate_by = None

    def get_queryset(self):
        params = self.request.GET
        self.country = params.get("country", "").strip()
        self.query = params.get("q", "").strip()
        self.min_days = parse_positive_int(params.get("min_days"), 1)
        self.sort = params.get("sort", "start")
        if self.sort not in TRIP_SORTING:
            self.sort = "start"

        trips = Trip.objects.annotate(
            notes_count=Count(
                "notes", filter=Q(notes__status=Note.Status.ACTIVE)
            ),
        )
        if self.country:
            trips = trips.filter(country=self.country)
        if self.min_days > 1:
            trips = trips.filter(duration_days__gte=self.min_days)
        if self.query:
            trips = trips.filter(text_search(self.query, "title", "country"))
        return trips.order_by(*TRIP_SORTING[self.sort][1])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        countries = (
            Trip.objects.order_by("country")
            .values_list("country", flat=True)
            .distinct()
        )
        return self.get_mixin_context(
            context,
            countries=countries,
            selected_country=self.country,
            min_days=self.min_days,
            query=self.query,
            sort=self.sort,
            sort_options=TRIP_SORTING,
        )


class TripDetailView(DataMixin, DetailView):
    """Карточка поездки по адресу со slug."""

    model = Trip
    template_name = "trips/trip_detail.html"

    def get_title_page(self):
        return self.object.title

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        trip = self.object
        # ссылки - только на доступные пользователю заметки; дни,
        # занятые чужими активными заметками, выводятся без текста
        visible = trip.notes.visible_to(self.request.user)
        return self.get_mixin_context(
            context,
            trip_notes=visible.select_related("traveler").order_by(
                "note_date", "id"
            ),
            other_busy_days=(
                trip.notes.active()
                .exclude(pk__in=visible.values("pk"))
                .order_by("note_date")
                .values_list("note_date", flat=True)
            ),
            today_free=not trip.notes.active().on_date(
                date.today()
            ).exists(),
        )


class AvailableTripsView(DataMixin, TemplateView):
    """Поездки, в которых на выбранный день ещё нет активной заметки."""

    template_name = "trips/available.html"
    title_page = "Дни без заметок"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = AvailableDateForm(self.request.GET or None)
        trips = Trip.objects.none()
        note_date = None
        if form.is_valid():
            note_date = form.cleaned_data["date"]
            # день занимают только активные заметки:
            # черновики и архивные заметки его не блокируют
            busy_trip_ids = (
                Note.objects.active().on_date(note_date).values("trip_id")
            )
            trips = (
                Trip.objects.filter(
                    start_date__lte=note_date, end_date__gte=note_date
                )
                .exclude(pk__in=busy_trip_ids)
                .order_by("title")
            )
        context.update(form=form, trips=trips, note_date=note_date)
        return context


class TripFormMixin:
    """Общие настройки формы поездки (с загрузкой фотографии)."""

    model = Trip
    form_class = TripForm
    template_name = "trips/trip_form.html"
    success_message = ""

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request, self.success_message.format(trip=self.object)
        )
        return response


class TripCreateView(
    PermissionRequiredMixin, DataMixin, TripFormMixin, CreateView
):
    """Новая поездка: нужно разрешение trips.add_trip (группа
    «Организаторы поездок»). Гостя отправляет на вход, пользователя
    без разрешения - на страницу 403."""

    permission_required = "trips.add_trip"
    title_page = "Новая поездка"
    success_message = "Поездка «{trip}» добавлена."


class TripUpdateView(
    PermissionRequiredMixin, DataMixin, TripFormMixin, UpdateView
):
    """Изменение поездки: нужно разрешение trips.change_trip."""

    permission_required = "trips.change_trip"
    success_message = "Поездка «{trip}» изменена."

    def get_title_page(self):
        return f"Изменение поездки «{self.object.title}»"

    def get_context_data(self, **kwargs):
        return super().get_context_data(is_edit=True, **kwargs)
