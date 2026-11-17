from django.db import migrations


def archived_to_status(apps, schema_editor):
    """is_archived=True -> status="archived", иначе "active"."""
    Note = apps.get_model("notes", "Note")
    Note.objects.filter(is_archived=True).update(status="archived")
    Note.objects.filter(is_archived=False).update(status="active")


def status_to_archived(apps, schema_editor):
    """Обратный перенос: активной считается только status="active"."""
    Note = apps.get_model("notes", "Note")
    Note.objects.update(is_archived=True)
    Note.objects.filter(status="active").update(is_archived=False)


class Migration(migrations.Migration):

    dependencies = [
        ("notes", "0002_note_status"),
    ]

    operations = [
        migrations.RunPython(archived_to_status, status_to_archived),
    ]
