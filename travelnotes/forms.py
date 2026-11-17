"""Общие средства для форм проекта."""
from django import forms


class BootstrapFormMixin:
    """Добавляет полям формы классы Bootstrap."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.Select):
                css = "form-select"
            elif isinstance(widget, (forms.CheckboxInput,)):
                css = "form-check-input"
            else:
                css = "form-control"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}"
            widget.attrs["class"] = widget.attrs["class"].strip()

    def full_clean(self):
        super().full_clean()
        # поля с ошибками подсвечиваются классом is-invalid
        for name in self.errors:
            if name in self.fields:
                widget = self.fields[name].widget
                widget.attrs["class"] += " is-invalid"
