"""Перенос данных из базы ПР7 (sqlite3) в модели Django."""
import sqlite3
from contextlib import closing

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from notes.models import Note
from travelers.models import Traveler, username_from_email
from trips.models import Trip


class Command(BaseCommand):
    help = "Перенести поездки, путешественников и заметки из базы ПР7."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            default=str(settings.LEGACY_DB_PATH),
            help="путь к базе ПР7 (по умолчанию data/travelnotes.sqlite)",
        )

    def handle(self, *args, **options):
        source = options["source"]
        try:
            conn = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
        except sqlite3.OperationalError as error:
            raise CommandError(f"Не удалось открыть {source}: {error}")

        with closing(conn):
            conn.row_factory = sqlite3.Row
            trips = conn.execute("SELECT * FROM trips").fetchall()
            travelers = conn.execute("SELECT * FROM travelers").fetchall()
            notes = conn.execute("SELECT * FROM notes").fetchall()

        # идентификаторы сохраняются, поэтому связи не теряются;
        # update_or_create позволяет запускать перенос повторно
        with transaction.atomic():
            for row in trips:
                Trip.objects.update_or_create(
                    id=row["id"],
                    defaults={
                        "title": row["title"],
                        "country": row["country"],
                        "start_date": row["start_date"],
                        "end_date": row["end_date"],
                    },
                )
            for row in travelers:
                data = {"name": row["name"], "email": row["email"]}
                # новый путешественник получает логин из адреса почты и
                # пароль, с которым войти нельзя (задаётся changepassword)
                login = username_from_email(
                    row["email"],
                    lambda name: Traveler.objects.filter(
                        username=name
                    ).exclude(id=row["id"]).exists(),
                )
                Traveler.objects.update_or_create(
                    id=row["id"],
                    defaults=data,
                    create_defaults={
                        **data, "username": login, "password": "!",
                    },
                )
            for row in notes:
                Note.objects.update_or_create(
                    id=row["id"],
                    defaults={
                        "trip_id": row["trip_id"],
                        "traveler_id": row["traveler_id"],
                        "note_date": row["note_date"],
                        "text": row["text"],
                        "status": (
                            Note.Status.ARCHIVED
                            if row["is_archived"]
                            else Note.Status.ACTIVE
                        ),
                    },
                )

        self.stdout.write(self.style.SUCCESS(
            f"Перенесено: поездок {len(trips)}, "
            f"путешественников {len(travelers)}, заметок {len(notes)}"
        ))
