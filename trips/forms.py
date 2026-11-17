from django import forms
from django.core.exceptions import ValidationError

from travelnotes.forms import BootstrapFormMixin

from .models import Trip

MAX_IMAGE_SIZE = 2 * 1024 * 1024  # 2 МБ


class AvailableDateForm(BootstrapFormMixin, forms.Form):
    """Выбор даты для поиска поездок без заметки."""

    date = forms.DateField(
        label="Дата",
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        error_messages={
            "required": "Укажите дату.",
            "invalid": "Неверный формат даты.",
        },
    )


class TripForm(BootstrapFormMixin, forms.ModelForm):
    """Создание и редактирование поездки, загрузка фотографии."""

    class Meta:
        model = Trip
        fields = ("title", "country", "start_date", "end_date", "image")
        widgets = {
            "start_date": forms.DateInput(
                attrs={"type": "date"}, format="%Y-%m-%d"
            ),
            "end_date": forms.DateInput(
                attrs={"type": "date"}, format="%Y-%m-%d"
            ),
        }
        help_texts = {
            "image": "JPG или PNG, не больше 2 МБ.",
        }

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and getattr(image, "size", 0) > MAX_IMAGE_SIZE:
            raise ValidationError("Файл больше 2 МБ.")
        return image

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get("start_date")
        end = cleaned.get("end_date")
        if start and end and end < start:
            self.add_error(
                "end_date", "Дата окончания не может быть раньше начала."
            )
        elif start and end and self.instance.pk:
            outside = self.instance.notes.exclude(
                note_date__range=(start, end)
            ).count()
            if outside:
                raise ValidationError(
                    f"Заметок вне нового периода: {outside}. Сначала "
                    "перенесите или удалите их."
                )
        return cleaned
