from django.db import migrations


def back_to_draft(apps, schema_editor):
    """The Planning step no longer exists: its Work Orders are drafts again, activated from there. Their history
    keeps it, and says so; nobody is recorded as having done it."""
    WorkOrder = apps.get_model("task_management", "WorkOrder")
    WorkOrderStatusHistory = apps.get_model("task_management", "WorkOrderStatusHistory")
    planned = list(WorkOrder.objects.filter(status="planning").values_list("pk", flat=True))
    WorkOrder.objects.filter(pk__in=planned).update(status="draft")
    WorkOrderStatusHistory.objects.bulk_create(
        WorkOrderStatusHistory(work_order_id=pk, from_status="planning", to_status="draft",
                               reason="The Planning step no longer exists.")
        for pk in planned
    )


class Migration(migrations.Migration):

    dependencies = [("task_management", "0008_deliverable_comments")]

    operations = [migrations.RunPython(back_to_draft, migrations.RunPython.noop)]
