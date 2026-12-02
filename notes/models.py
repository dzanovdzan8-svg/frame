from django.conf import settings
from django.db import models
from django.db.models import Q

from trips.models import Trip

BUSY_DAY_MESSAGE = (
    "На этот день поездки уже есть активная заметка. "
    "Выберите другой день или сохраните заметку как черновик."
)


class NoteQuerySet(models.QuerySet):
    """Типовые выборки заметок."""

    def active(self):
        return self.filter(status=Note.Status.ACTIVE)

    def drafts(self):
        return self.filter(status=Note.Status.DRAFT)

    def archived(self):
        return self.filter(status=Note.Status.ARCHIVED)

    def with_related(self):
        """Заметки вместе с поездкой и автором одним запросом (JOIN)."""
        return self.select_related("trip", "traveler")

    def visible_to(self, user):
        """Заметки, которые пользователь может просматривать (ПР14):
        свои, а при разрешении view_all_notes - все."""
        if not user.is_authenticated:
            return self.none()
        if user.has_perm("notes.view_all_notes"):
            return self
        return self.filter(traveler=user)

    def owned_by(self, user):
        """Заметки, которые пользователь может изменять: только свои."""
        if not user.is_authenticated:
            return self.none()
        return self.filter(traveler=user)

    def on_date(self, day):
        return self.filter(note_date=day)

    def blocking(self, trip, day, exclude_pk=None):
        """Активные заметки, которые занимают день поездки."""
        return self.active().filter(trip=trip, note_date=day).exclude(
            pk=exclude_pk
        )


class Note(models.Model):
    """Заметка путешественника об одном дне поездки."""

    class Status(models.TextChoices):
        # заметка опубликована и занимает день поездки
        ACTIVE = "active", "Активна"
        # набросок: день не занимает, можно дописать позже
        DRAFT = "draft", "Черновик"
        # заметка убрана в архив и день не занимает
        ARCHIVED = "archived", "В архиве"

    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name="notes",
        verbose_name="поездка",
    )
    traveler = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="notes",
        verbose_name="автор",
    )
    note_date = models.DateField("дата")
    text = models.TextField("текст", blank=True, default="")
    status = models.CharField(
        "статус",
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    objects = NoteQuerySet.as_manager()

    class Meta:
        ordering = ["note_date", "id"]
        verbose_name = "заметка"
        verbose_name_plural = "заметки"
        # собственное разрешение (ПР14): видеть заметки всех авторов
        permissions = [
            (
                "view_all_notes",
                "Может просматривать заметки всех путешественников",
            ),
        ]
        constraints = [
            # на один день поездки - одна активная заметка
            models.UniqueConstraint(
                fields=["trip", "note_date"],
                condition=Q(status="active"),
                name="unique_active_note_per_trip_day",
                violation_error_message=BUSY_DAY_MESSAGE,
            ),
        ]

    def __str__(self):
        return f"Заметка №{self.pk} ({self.note_date})"

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    def archive(self):
        """Перенести заметку в архив: день поездки освобождается."""
        self.status = self.Status.ARCHIVED
        self.save(update_fields=["status"])
