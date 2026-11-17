from datetime import date

from django.db import models
from django.db.models import F, Q


class Trip(models.Model):
    """Поездка: маршрут с датами начала и окончания."""

    title = models.CharField("название", max_length=200)
    country = models.CharField("страна", max_length=100)
    start_date = models.DateField("дата начала")
    end_date = models.DateField("дата окончания")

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

    @property
    def duration_days(self):
        """Длительность поездки в днях (оба дня включительно)."""
        return (self.end_date - self.start_date).days + 1

    def includes_day(self, day: date) -> bool:
        """Попадает ли дата в период поездки."""
        return self.start_date <= day <= self.end_date
