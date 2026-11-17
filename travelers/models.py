from django.db import models


class Traveler(models.Model):
    """Путешественник - автор заметок."""

    name = models.CharField("имя", max_length=150)
    email = models.EmailField("электронная почта", unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "путешественник"
        verbose_name_plural = "путешественники"

    def __str__(self):
        return self.name
