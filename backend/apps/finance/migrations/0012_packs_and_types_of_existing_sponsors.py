"""The five packs, with nothing but their name, and the type of the sponsors saved before: those with an amount give
money. What the others give is written in words: their type stays empty, to fill in by hand."""

from django.db import migrations

PACKS = ["I4", "V6", "V8", "V10", "V12"]


def fill(apps, schema_editor):
    SponsorPack = apps.get_model("finance", "SponsorPack")
    for position, code in enumerate(PACKS, start=1):
        SponsorPack.objects.get_or_create(code=code, defaults={"position": position})
    Sponsorship = apps.get_model("finance", "Sponsorship")
    Sponsorship.objects.filter(amount__gt=0, types=[]).update(types=["finances"])


class Migration(migrations.Migration):

    dependencies = [("finance", "0011_sponsors_table_and_packs")]

    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
