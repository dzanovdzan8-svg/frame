"""Создание групп пользователей с правами (ПР14).

    python manage.py setup_groups

Команду можно запускать повторно: группы не дублируются,
их права приводятся к списку ниже.
"""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

GROUPS = {
    "Организаторы поездок": [
        ("trips", "add_trip"),
        ("trips", "change_trip"),
        ("trips", "view_trip"),
    ],
    "Модераторы заметок": [
        ("notes", "view_note"),
        ("notes", "view_all_notes"),
    ],
}


class Command(BaseCommand):
    help = "Создаёт группы «Организаторы поездок» и «Модераторы заметок»."

    def handle(self, *args, **options):
        for name, codenames in GROUPS.items():
            group, created = Group.objects.get_or_create(name=name)
            permissions = [
                Permission.objects.get(
                    content_type__app_label=app_label, codename=codename
                )
                for app_label, codename in codenames
            ]
            group.permissions.set(permissions)
            state = "создана" if created else "обновлена"
            self.stdout.write(
                f"Группа «{name}» {state}: "
                + ", ".join(f"{a}.{c}" for a, c in codenames)
            )
