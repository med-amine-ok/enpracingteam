from django.db import migrations
from django.utils import timezone

NOTES = {
    "validated": ("resolved", "Closed automatically: the Deliverable was validated."),
    "cancelled": ("cancelled", "Closed automatically: the Deliverable was cancelled."),
}


def close(apps, schema_editor):
    """Blockers left open on finished Deliverables before the services closed them: nobody is recorded as having
    done it."""
    Blocker = apps.get_model("task_management", "Blocker")
    BlockerResolution = apps.get_model("task_management", "BlockerResolution")
    Deliverable = apps.get_model("task_management", "Deliverable")
    moment = timezone.now()
    for deliverable_status, (blocker_status, note) in NOTES.items():
        for blocker in Blocker.objects.filter(status="open", deliverable__status=deliverable_status):
            blocker.status = blocker_status
            blocker.resolution_note = note
            if blocker_status == "resolved":
                blocker.resolved_at = moment
                BlockerResolution.objects.get_or_create(
                    blocker=blocker, defaults={"resolution_note": note, "related_blocker_id": blocker.previous_id}
                )
            blocker.save()
    Deliverable.objects.filter(status__in=NOTES).exclude(execution_state="normal").update(execution_state="normal")


class Migration(migrations.Migration):

    dependencies = [("task_management", "0004_validated_progress_and_project_departments")]

    operations = [migrations.RunPython(close, migrations.RunPython.noop)]
