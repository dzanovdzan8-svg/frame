from django import forms
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError

from travelers.models import Traveler
from travelnotes.forms import BootstrapFormMixin
from trips.models import Trip

from .models import BUSY_DAY_MESSAGE, Note

STATUS_CHOICES = [
    ("active", "Активные"),
    ("draft", "Черновики"),
    ("archived", "Архивные"),
    ("all", "Все"),
]

SORT_CHOICES = [
    ("date", "Дата ↑"),
    ("-date", "Дата ↓"),
    ("trip", "Поездка"),
    ("author", "Автор"),
]


class NoteFilterForm(BootstrapFormMixin, forms.Form):
    """Фильтр списка заметок (GET-параметры)."""

    q = forms.CharField(
        label="Поиск",
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={"type": "search", "placeholder": "текст или поездка"}
        ),
    )
    date_from = forms.DateField(
        label="С даты",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    date_to = forms.DateField(
        label="По дату",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    trip = forms.ModelChoiceField(
        label="Поездка",
        queryset=Trip.objects.order_by("title"),
        required=False,
        empty_label="Все",
    )
    traveler = forms.ModelChoiceField(
        label="Автор",
        queryset=Traveler.objects.all(),
        required=False,
        empty_label="Все",
    )
    status = forms.ChoiceField(
        label="Статус",
        choices=STATUS_CHOICES,
        required=False,
    )
    sort = forms.ChoiceField(
        label="Сортировка",
        choices=SORT_CHOICES,
        required=False,
    )

    def __init__(self, *args, can_view_all=False, **kwargs):
        super().__init__(*args, **kwargs)
        # фильтр по автору нужен только модератору, который видит
        # заметки всех путешественников
        if not can_view_all:
            del self.fields["traveler"]
            self.fields["sort"].choices = [
                choice for choice in SORT_CHOICES if choice[0] != "author"
            ]

    def clean_q(self):
        return self.cleaned_data["q"].strip()

    def clean(self):
        cleaned = super().clean()
        date_from = cleaned.get("date_from")
        date_to = cleaned.get("date_to")
        if date_from and date_to and date_from > date_to:
            raise ValidationError(
                "Начало периода не может быть позже его окончания."
            )
        return cleaned


class NoteForm(BootstrapFormMixin, forms.ModelForm):
    """Создание и редактирование заметки."""

    class Meta:
        model = Note
        # пользователь управляет только этими полями
        # автор не выбирается в форме: им становится текущий пользователь
        fields = ("trip", "note_date", "text", "status")
        widgets = {
            "note_date": forms.DateInput(
                attrs={"type": "date"}, format="%Y-%m-%d"
            ),
            "text": forms.Textarea(
                attrs={"rows": 5, "placeholder": "Что запомнилось за день"}
            ),
        }
        labels = {
            "note_date": "День поездки",
            "text": "Текст заметки",
        }
        help_texts = {
            "note_date": "Дата должна входить в период поездки.",
            "status": "На один день поездки – одна активная заметка; "
                      "черновик и архивная заметка день не занимают.",
        }

    def clean_text(self):
        text = self.cleaned_data["text"].strip()
        if len(text) < 5:
            raise ValidationError(
                "Напишите хотя бы несколько слов (не меньше 5 символов)."
            )
        return text

    def clean(self):
        cleaned = super().clean()
        trip = cleaned.get("trip")
        note_date = cleaned.get("note_date")
        status = cleaned.get("status")
        if not trip or not note_date:
            return cleaned

        if not trip.includes_day(note_date):
            self.add_error(
                "note_date",
                f"Поездка «{trip}» проходит с "
                f"{trip.start_date:%d.%m.%Y} по {trip.end_date:%d.%m.%Y}.",
            )
            return cleaned

        # при редактировании сама заметка не должна занимать свой день
        if status == Note.Status.ACTIVE and Note.objects.blocking(
            trip, note_date, exclude_pk=self.instance.pk
        ).exists():
            raise ValidationError(BUSY_DAY_MESSAGE)
        return cleaned

    def full_clean(self):
        super().full_clean()
        # занятость дня проверяется в clean(), а затем ещё раз
        # ограничением UniqueConstraint модели с тем же текстом;
        # одинаковые сообщения показываем один раз
        errors = self._errors.get(NON_FIELD_ERRORS) if self._errors else None
        if errors:
            unique = list(dict.fromkeys(errors))
            self._errors[NON_FIELD_ERRORS] = self.error_class(
                unique, error_class="nonfield"
            )
