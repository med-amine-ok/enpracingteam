from django.db import migrations


def backfill_subsystems_forward(apps, schema_editor):
    LifecycleStep = apps.get_model("subsystems", "LifecycleStep")
    Subsystem = apps.get_model("subsystems", "Subsystem")
    SubsystemStatusHistory = apps.get_model("subsystems", "SubsystemStatusHistory")
    SubsystemStepProgress = apps.get_model("subsystems", "SubsystemStepProgress")

    # 1. Sync is_validation_step and is_system_seeded on existing global LifecycleSteps.
    for step in LifecycleStep.objects.filter(project__isnull=True):
        changed = False
        if step.is_validation_step != step.requires_validation:
            step.is_validation_step = step.requires_validation
            changed = True
        if step.step_order in range(1, 8) and not step.is_system_seeded:
            step.is_system_seeded = True
            changed = True
        if changed:
            step.save(update_fields=["is_validation_step", "is_system_seeded"])

    # 2. Backfill SubsystemStepProgress.step_order cleanly per subsystem.
    step_orders = dict(LifecycleStep.objects.values_list("id", "step_order"))
    by_sub = {}
    for row in SubsystemStepProgress.objects.filter(step_order=0).order_by("subsystem_id", "id"):
        by_sub.setdefault(row.subsystem_id, []).append(row)

    for sub_id, rows in by_sub.items():
        used = set(
            SubsystemStepProgress.objects.filter(subsystem_id=sub_id, step_order__gt=0).values_list(
                "step_order", flat=True
            )
        )
        rows.sort(key=lambda r: (step_orders.get(r.lifecycle_step_id, 9999), r.id))
        next_fallback = max(used, default=0) + 1
        for row in rows:
            candidate = step_orders.get(row.lifecycle_step_id, 0)
            if candidate > 0 and candidate not in used:
                assigned = candidate
            else:
                while next_fallback in used:
                    next_fallback += 1
                assigned = next_fallback
                next_fallback += 1
            used.add(assigned)
            row.step_order = assigned
            row.save(update_fields=["step_order"])

    # 3. Ensure every pre-existing Subsystem has an initial SubsystemStatusHistory row.
    existing_hist_sub_ids = set(
        SubsystemStatusHistory.objects.values_list("subsystem_id", flat=True).distinct()
    )
    to_create = []
    for sub in Subsystem.objects.exclude(id__in=existing_hist_sub_ids):
        to_create.append(
            SubsystemStatusHistory(
                subsystem=sub,
                from_status="",
                to_status=sub.status,
                source="migration",
                changed_by=None,
                reason="Initial status snapshot backfilled during Phase 3 migration.",
                changed_at=sub.created_at,
            )
        )
    if to_create:
        SubsystemStatusHistory.objects.bulk_create(to_create)


def backfill_subsystems_reverse(apps, schema_editor):
    SubsystemStatusHistory = apps.get_model("subsystems", "SubsystemStatusHistory")
    SubsystemStatusHistory.objects.filter(source="migration").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("subsystems", "0004_history_custom_lifecycles_and_assignments"),
    ]

    operations = [
        migrations.RunPython(backfill_subsystems_forward, backfill_subsystems_reverse),
    ]
