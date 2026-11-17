from django.db import migrations

from travelnotes.slugs import slugify_ru


def fill_slugs(apps, schema_editor):
    """Заполнить slug у поездок, созданных до появления поля."""
    Trip = apps.get_model("trips", "Trip")
    used = set()
    for trip in Trip.objects.order_by("id"):
        base = slugify_ru(trip.title, 196)
        slug, number = base, 2
        while slug in used:
            slug = f"{base}-{number}"
            number += 1
        used.add(slug)
        trip.slug = slug
        trip.save(update_fields=["slug"])


class Migration(migrations.Migration):

    dependencies = [
        ("trips", "0002_slug_and_duration"),
    ]

    operations = [
        migrations.RunPython(fill_slugs, migrations.RunPython.noop),
    ]
