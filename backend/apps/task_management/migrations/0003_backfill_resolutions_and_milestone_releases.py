"""Backfill BlockerResolution, DependencyMilestoneRelease, and TimeInput.snapshot for existing rows."""

from django.db import migrations


def backfill_task_management_records(apps, schema_editor):
    Blocker = apps.get_model("task_management", "Blocker")
    BlockerResolution = apps.get_model("task_management", "BlockerResolution")
    DependencyLink = apps.get_model("task_management", "DependencyLink")
    DependencyMilestoneRelease = apps.get_model("task_management", "DependencyMilestoneRelease")
    FirstCompleteSubmissionSnapshot = apps.get_model("task_management", "FirstCompleteSubmissionSnapshot")
    TimeInput = apps.get_model("task_management", "TimeInput")

    # 1. Backfill BlockerResolution for any already-resolved blockers
    existing_resolutions = set(BlockerResolution.objects.values_list("blocker_id", flat=True))
    resolutions_to_create = []
    for blocker in Blocker.objects.filter(status="resolved").exclude(pk__in=existing_resolutions):
        resolutions_to_create.append(
            BlockerResolution(
                blocker_id=blocker.pk,
                resolved_by_id=blocker.resolved_by_id,
                resolution_note=blocker.resolution_note or "Resolved",
                related_blocker_id=blocker.previous_id,
            )
        )
    if resolutions_to_create:
        BlockerResolution.objects.bulk_create(resolutions_to_create)
        for blocker in Blocker.objects.filter(status="resolved", resolved_at__isnull=False):
            BlockerResolution.objects.filter(blocker_id=blocker.pk).update(resolved_at=blocker.resolved_at)

    # 2. Backfill DependencyMilestoneRelease for milestone-gated DependencyLinks
    existing_releases = set(DependencyMilestoneRelease.objects.values_list("dependency_link_id", flat=True))
    releases_to_create = []
    for link in DependencyLink.objects.filter(release_milestone_id__isnull=False).exclude(pk__in=existing_releases):
        releases_to_create.append(
            DependencyMilestoneRelease(
                dependency_link_id=link.pk,
                milestone_id=link.release_milestone_id,
                verified_at=link.released_at,
                verified_by_id=link.manual_release_by_id if link.manually_released else None,
            )
        )
    if releases_to_create:
        DependencyMilestoneRelease.objects.bulk_create(releases_to_create)

    # 3. Backfill TimeInput.snapshot from matching FirstCompleteSubmissionSnapshot rows
    snapshots_by_del = dict(
        FirstCompleteSubmissionSnapshot.objects.values_list("deliverable_id", "id")
    )
    for ti in TimeInput.objects.filter(snapshot_id__isnull=True):
        snap_id = snapshots_by_del.get(ti.deliverable_id)
        if snap_id is not None:
            TimeInput.objects.filter(pk=ti.pk).update(snapshot_id=snap_id)


class Migration(migrations.Migration):

    dependencies = [
        ("task_management", "0002_subsystems_resolutions_and_milestone_releases"),
    ]

    operations = [
        migrations.RunPython(backfill_task_management_records, migrations.RunPython.noop),
    ]
