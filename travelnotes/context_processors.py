"""Контекстные процессоры: общие данные для всех шаблонов."""
from django.db.models import Count, Q

from notes.models import Note
from trips.models import Trip


def site_summary(request):
    """Число поездок и активных заметок для навигации (один запрос)."""
    summary = Trip.objects.aggregate(
        trips=Count("id", distinct=True),
        active_notes=Count(
            "notes",
            filter=Q(notes__status=Note.Status.ACTIVE),
            distinct=True,
        ),
    )
    return {
        "nav_trips_count": summary["trips"],
        "nav_active_notes_count": summary["active_notes"],
    }
