from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Avg, Count, F, Max, Min, Q, Sum
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from travelers.models import Traveler
from travelnotes.query_utils import parse_date, parse_positive_int, text_search
from travelnotes.utils import DataMixin
from trips.models import Trip

from .forms import NoteFilterForm, NoteForm
from .models import Note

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
DEFAULT_SORT = "date"


class NoteListView(LoginRequiredMixin, DataMixin, ListView):
    """Список заметок с фильтрами, сортировкой и пагинацией.

    Обычный путешественник видит только свои заметки, модератор
    (разрешение notes.view_all_notes) - заметки всех авторов.
    """

    model = Note
    template_name = "notes/note_list.html"
    context_object_name = "notes"
    title_page = "Заметки"
    paginate_by = 5
    # пустой результат фильтра - обычная страница «Заметки не найдены»
    allow_empty = True

    def get_queryset(self):
        # форма заполняется GET-параметрами; некорректные значения
        # превращаются в ошибки формы, а не в исключения
        self.can_view_all = self.request.user.has_perm(
            "notes.view_all_notes"
        )
        self.filter_form = NoteFilterForm(
            self.request.GET or None, can_view_all=self.can_view_all
        )
        filters = (
            self.filter_form.cleaned_data
            if self.filter_form.is_valid() else {}
        )
        self.status = filters.get("status") or "active"
        sort = filters.get("sort") or DEFAULT_SORT

        notes = Note.objects.visible_to(self.request.user).filter(
            STATUSES[self.status][1]
        )
        if filters.get("trip"):
            notes = notes.filter(trip=filters["trip"])
        if filters.get("traveler"):
            notes = notes.filter(traveler=filters["traveler"])
        if filters.get("date_from"):
            notes = notes.filter(note_date__gte=filters["date_from"])
        if filters.get("date_to"):
            notes = notes.filter(note_date__lte=filters["date_to"])
        if filters.get("q"):
            notes = notes.filter(
                text_search(filters["q"], "text", "trip__title")
            )
        # values() возвращает словари с нужными полями; данные поездки и
        # автора берутся через JOIN, поэтому select_related() не нужен
        return (
            notes.order_by(*NOTE_SORTING[sort][1])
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

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            form=self.filter_form,
            status=self.status,
            statuses=STATUSES,
            total=context["paginator"].count,
            active_count=Note.objects.visible_to(self.request.user)
            .active().count(),
            can_view_all=self.can_view_all,
        )


class NoteDetailView(LoginRequiredMixin, DataMixin, DetailView):
    """Карточка заметки. Чужая заметка (без разрешения модератора)
    не попадает в выборку, поэтому отвечает 404."""

    model = Note
    template_name = "notes/note_detail.html"
    pk_url_kwarg = "note_id"

    def get_queryset(self):
        # поездка и автор приходят одним запросом (JOIN)
        return Note.objects.visible_to(self.request.user).with_related()

    def get_title_page(self):
        return f"Заметка №{self.object.pk}"


class NoteFormMixin(LoginRequiredMixin):
    """Общие настройки создания и редактирования заметки."""

    model = Note
    form_class = NoteForm
    template_name = "notes/note_form.html"
    success_message = ""

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request, self.success_message.format(pk=self.object.pk)
        )
        return response

    def get_success_url(self):
        return reverse("notes:detail", args=[self.object.pk])


class NoteCreateView(NoteFormMixin, DataMixin, CreateView):
    """Новая заметка. Начальные поездку и дату можно передать в адресе:
    /notes/create/?trip=1&date=2026-07-15."""

    title_page = "Новая заметка"
    success_message = "Заметка №{pk} сохранена."

    def get_initial(self):
        initial = super().get_initial()
        trip_id = parse_positive_int(self.request.GET.get("trip"))
        if trip_id:
            initial["trip"] = trip_id
        note_date = parse_date(self.request.GET.get("date"))
        if note_date:
            initial["note_date"] = note_date
        return initial

    def form_valid(self, form):
        # автор заметки - всегда текущий пользователь, в форме его нет
        form.instance.traveler = self.request.user
        return super().form_valid(form)


class NoteUpdateView(NoteFormMixin, DataMixin, UpdateView):
    """Редактирование заметки. Проверка занятости дня в NoteForm
    исключает саму заметку (exclude_pk=self.instance.pk).
    Изменять можно только свои заметки, для чужих - 404."""

    pk_url_kwarg = "note_id"
    success_message = "Заметка №{pk} изменена."

    def get_queryset(self):
        return Note.objects.owned_by(self.request.user)

    def get_title_page(self):
        return f"Изменение заметки №{self.object.pk}"

    def get_context_data(self, **kwargs):
        return super().get_context_data(is_edit=True, **kwargs)


class NoteDeleteView(LoginRequiredMixin, DataMixin, DeleteView):
    """Удаление: GET - страница подтверждения, POST - удаление.
    Удалить можно только свою заметку."""

    model = Note
    template_name = "notes/note_confirm_delete.html"
    pk_url_kwarg = "note_id"
    success_url = reverse_lazy("notes:list")

    def get_queryset(self):
        return Note.objects.owned_by(self.request.user).with_related()

    def get_title_page(self):
        return f"Удаление заметки №{self.object.pk}"

    def form_valid(self, form):
        note_id = self.object.pk
        response = super().form_valid(form)
        messages.success(self.request, f"Заметка №{note_id} удалена.")
        return response


@login_required
@require_POST
def note_archive(request, note_id):
    """Перенос в архив - изменение статуса, запись остаётся в базе.
    Архивировать можно только свою заметку."""
    note = get_object_or_404(Note.objects.owned_by(request.user), pk=note_id)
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


class StatisticsView(DataMixin, TemplateView):
    """Статистика по поездкам, авторам и статусам заметок.

    Счётчики доступны всем, список последних заметок - только из
    заметок, видимых пользователю (у гостя он пуст)."""

    template_name = "notes/statistics.html"
    title_page = "Статистика"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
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
        trip_stats = Trip.objects.annotate(
            notes_count=active_notes
        ).order_by("-notes_count", "title")
        traveler_stats = Traveler.objects.annotate(
            notes_count=active_notes
        ).order_by("-notes_count", "name")
        country_stats = (
            Trip.objects.values("country")
            .annotate(
                trips_count=Count("id"), total_days=Sum("duration_days")
            )
            .order_by("-trips_count", "country")
        )
        context.update(
            summary=summary,
            status_counts=status_counts,
            notes_count=status_counts["active"],
            archived_count=status_counts["archived"],
            trip_stats=trip_stats,
            traveler_stats=traveler_stats,
            country_stats=country_stats,
            busy_trips=trip_stats.filter(notes_count__gt=1),
            # ссылки ведут на карточки заметок, поэтому в блок попадают
            # только заметки, которые пользователь может открыть
            latest_notes=(
                Note.objects.visible_to(self.request.user)
                .active()
                .select_related("trip")
                .order_by("-note_date", "-id")[:3]
            ),
        )
        return context
