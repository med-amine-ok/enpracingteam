from django.db import migrations


def repair(apps, schema_editor):
    """Records made before the services did it themselves: validated work is at 100 %, and a department with
    official work in a project is in the project's own list of departments."""
    Deliverable = apps.get_model("task_management", "Deliverable")
    WorkOrder = apps.get_model("task_management", "WorkOrder")
    Project = apps.get_model("projects", "Project")
    Deliverable.objects.filter(status="validated").exclude(progress=100).update(progress=100)
    pairs = (
        WorkOrder.objects.filter(project__isnull=False)
        .exclude(proposal_status__in=("draft", "pending_review", "rejected", "cancelled"))
        .order_by().values_list("project_id", "department_id").distinct()
    )
    for project_id, department_id in pairs:
        Project.objects.get(pk=project_id).departments.add(department_id)


class Migration(migrations.Migration):

    dependencies = [
        ("projects", "0011_remove_standalone_hierarchy_role"),
        ("task_management", "0003_backfill_resolutions_and_milestone_releases"),
    ]

    operations = [migrations.RunPython(repair, migrations.RunPython.noop)]
