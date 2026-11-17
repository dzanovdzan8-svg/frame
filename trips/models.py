from datetime import date

from django.db import models
from django.db.models import F, FloatField, Func, IntegerField, Q, Value
from django.db.models.functions import Cast
from django.urls import reverse

from travelnotes.slugs import unique_slug


class Trip(models.Model):
    """Поездка: маршрут с датами начала и окончания."""

    title = models.CharField("название", max_length=200)
    slug = models.SlugField(
        "URL-идентификатор",
        max_length=200,
        unique=True,
        editable=False,
        help_text="Формируется автоматически из названия.",
    )
    country = models.CharField("страна", max_length=100)
    start_date = models.DateField("дата начала")
    end_date = models.DateField("дата окончания")
    image = models.ImageField(
        "фотография",
        upload_to="trips/",
        blank=True,
    )
    # Длительность в днях (оба дня включительно) считает сама база:
    # julianday(end_date) - julianday(start_date) + 1
    duration_days = models.GeneratedField(
        expression=Cast(
            Func(F("end_date"), function="julianday",
                 output_field=FloatField())
            - Func(F("start_date"), function="julianday",
                   output_field=FloatField()),
            IntegerField(),
        )
        + Value(1),
        output_field=IntegerField(),
        db_persist=True,
        verbose_name="длительность, дн.",
    )

    class Meta:
        ordering = ["start_date", "id"]
        verbose_name = "поездка"
        verbose_name_plural = "поездки"
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="trip_end_not_before_start",
            ),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Trip, self.title, exclude_pk=self.pk)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("trips:detail", args=[self.slug])

    def includes_day(self, day: date) -> bool:
        """Попадает ли дата в период поездки."""
        return self.start_date <= day <= self.end_date
