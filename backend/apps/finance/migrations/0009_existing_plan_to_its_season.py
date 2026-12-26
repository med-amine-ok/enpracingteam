"""
One budget plan per season (2/3): the existing plan goes to its season. No line is changed or removed.

The team's workbook is last season's budget (told by the user on 26/12/2026). A plan imported from it (its lines
have a `source_row`) therefore goes to the season before the current one, created if needed, and the current season
starts with no plan. A plan typed in by hand, or still empty, is the current season's.
"""

from django.db import migrations


def attach(apps, schema_editor):
    Block = apps.get_model("finance", "BudgetBlock")
    Item = apps.get_model("finance", "BudgetItem")
    Season = apps.get_model("task_management", "Season")
    if not Block.objects.filter(season__isnull=True).exists():
        return
    current = Season.objects.filter(is_active=True).first() or Season.objects.order_by("-year", "-id").first()
    from_workbook = Item.objects.filter(source_row__isnull=False).exists()
    if current is not None and not from_workbook:
        season = current
    else:
        year = current.year - 1 if current is not None else 2026
        season = Season.objects.filter(year=year).order_by("id").first()
        if season is None:
            label = f"{year - 1}-{year}"
            season = Season.objects.create(code=f"s{label}", year=year, label=label)
    Block.objects.filter(season__isnull=True).update(season=season)


class Migration(migrations.Migration):

    dependencies = [("finance", "0008_budget_block_season")]

    operations = [migrations.RunPython(attach, migrations.RunPython.noop)]
