"""Контекстные процессоры: общие данные для всех шаблонов."""
from notes.models import Note
from trips.models import Trip


def site_summary(request):
    """Счётчики и признаки для навигации.

    Число активных заметок считается по тем заметкам, которые
    пользователь может открыть: свои, а у модератора - все.
    can_manage_trips - может ли пользователь добавлять поездки
    (разрешение trips.add_trip, группа «Организаторы поездок»).
    """
    user = request.user
    if user.is_authenticated:
        active_notes = Note.objects.visible_to(user).active().count()
    else:
        active_notes = 0
    return {
        "nav_trips_count": Trip.objects.count(),
        "nav_active_notes_count": active_notes,
        "can_manage_trips": user.has_perm("trips.add_trip"),
    }
