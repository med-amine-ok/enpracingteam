"""Tasks are deleted (apps/tasks/migrations/0008_delete_tasks.py): an exit recorded for one keeps its name in its notes."""

from django.db import migrations


def keep_the_name_in_the_notes(apps, schema_editor):
    StockMovement = apps.get_model("inventory", "StockMovement")
    for movement in StockMovement.objects.filter(related_task__isnull=False).select_related("related_task"):
        name = f"Tâche : {movement.related_task.title}"
        movement.notes = f"{movement.notes} ({name})" if movement.notes.strip() else name
        movement.save(update_fields=["notes"])


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0006_stockitem_unit_and_deliverable"),
        ("tasks", "0007_task_department"),
    ]

    operations = [
        migrations.RunPython(keep_the_name_in_the_notes, migrations.RunPython.noop),
        migrations.RemoveField(model_name="stockmovement", name="related_task"),
    ]
