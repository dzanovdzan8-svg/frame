"""Контекстные процессоры: общие данные для всех шаблонов."""
from notes.models import Note
from trips.models import Trip


def site_summary(request):
    """Счётчики для навигации.

    Число активных заметок считается по тем заметкам, которые
    пользователь может открыть: свои, а у модератора - все.
    """
    user = request.user
    if user.is_authenticated:
        active_notes = Note.objects.visible_to(user).active().count()
    else:
        active_notes = 0
    return {
        "nav_trips_count": Trip.objects.count(),
        "nav_active_notes_count": active_notes,
    }
