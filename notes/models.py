from django.db import models
from django.db.models import Q

from travelers.models import Traveler
from trips.models import Trip


class Note(models.Model):
    """Заметка путешественника об одном дне поездки."""

    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name="notes",
        verbose_name="поездка",
    )
    traveler = models.ForeignKey(
        Traveler,
        on_delete=models.PROTECT,
        related_name="notes",
        verbose_name="автор",
    )
    note_date = models.DateField("дата")
    text = models.TextField("текст", blank=True, default="")
    is_archived = models.BooleanField("в архиве", default=False)

    class Meta:
        ordering = ["note_date", "id"]
        verbose_name = "заметка"
        verbose_name_plural = "заметки"
        constraints = [
            # на один день поездки - одна активная заметка
            models.UniqueConstraint(
                fields=["trip", "note_date"],
                condition=Q(is_archived=False),
                name="unique_active_note_per_trip_day",
            ),
        ]

    def __str__(self):
        return f"Заметка №{self.pk} ({self.note_date})"

    def archive(self):
        """Перенести заметку в архив: день поездки освобождается."""
        self.is_archived = True
        self.save(update_fields=["is_archived"])
