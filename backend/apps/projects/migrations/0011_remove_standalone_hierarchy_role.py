# Generated for Project Classification & Executable Program hierarchy consolidation.

from django.db import migrations, models
from django.db.models import Q


def forwards_migrate_hierarchy(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    ProjectWizardDraft = apps.get_model("projects", "ProjectWizardDraft")

    # 1. Club projects always have hierarchy_role = NULL and no parent_project.
    Project.objects.filter(project_type="club").update(
        hierarchy_role=None,
        parent_project=None,
    )

    # 2. Technical projects with a parent_project are always Parts.
    Project.objects.filter(
        project_type="technical",
        parent_project__isnull=False,
    ).update(hierarchy_role="part")

    # 3. Technical projects without a parent_project (including legacy standalone like rov-2027) become Programs.
    Project.objects.filter(
        project_type="technical",
        parent_project__isnull=True,
    ).exclude(hierarchy_role="program").update(hierarchy_role="program")

    # 4. Normalize existing wizard draft payloads.
    for draft in ProjectWizardDraft.objects.all().only("id", "workflow_type", "payload"):
        payload = dict(draft.payload or {})
        basics = payload.get("basics")
        if not isinstance(basics, dict):
            continue
        basics = dict(basics)
        changed = False
        if draft.workflow_type == "club":
            if basics.get("hierarchy_role") is not None:
                basics["hierarchy_role"] = None
                changed = True
            if basics.get("parent_project_id") is not None:
                basics["parent_project_id"] = None
                changed = True
        else:
            role = basics.get("hierarchy_role")
            if role not in ("program", "part"):
                basics["hierarchy_role"] = "part" if basics.get("parent_project_id") else "program"
                changed = True
        if changed:
            payload["basics"] = basics
            draft.payload = payload
            draft.save(update_fields=["payload"])


def backwards_restore_standalone(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    ProjectWizardDraft = apps.get_model("projects", "ProjectWizardDraft")

    # Restore Club projects to legacy "standalone".
    Project.objects.filter(project_type="club", hierarchy_role__isnull=True).update(
        hierarchy_role="standalone"
    )
    # Restore Technical Programs with 0 child Parts (e.g. rov-2027) to legacy "standalone",
    # keeping Programs with Parts (e.g. fs-2027) as "program".
    Project.objects.filter(
        project_type="technical",
        hierarchy_role="program",
        sub_projects__isnull=True,
    ).update(hierarchy_role="standalone")
    # Safety net before AlterField back to non-null.
    Project.objects.filter(hierarchy_role__isnull=True).update(hierarchy_role="standalone")

    for draft in ProjectWizardDraft.objects.all().only("id", "workflow_type", "payload"):
        payload = dict(draft.payload or {})
        basics = payload.get("basics")
        if not isinstance(basics, dict):
            continue
        basics = dict(basics)
        if draft.workflow_type == "club" and basics.get("hierarchy_role") is None:
            basics["hierarchy_role"] = "standalone"
            payload["basics"] = basics
            draft.payload = payload
            draft.save(update_fields=["payload"])


class Migration(migrations.Migration):

    dependencies = [
        ("projects", "0010_remove_projectmember_uq_pm_active_proj_mem_role_unit_and_more"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="project",
            name="ck_project_hierarchy_parent_consistency",
        ),
        migrations.AlterField(
            model_name="project",
            name="hierarchy_role",
            field=models.CharField(
                blank=True,
                choices=[("program", "Program"), ("part", "Part")],
                default=None,
                max_length=20,
                null=True,
                verbose_name="hierarchy role",
            ),
        ),
        migrations.RunPython(
            forwards_migrate_hierarchy,
            backwards_restore_standalone,
        ),
        migrations.AddConstraint(
            model_name="project",
            constraint=models.CheckConstraint(
                condition=(
                    Q(
                        project_type="club",
                        hierarchy_role__isnull=True,
                        parent_project__isnull=True,
                    )
                    | Q(
                        project_type="technical",
                        hierarchy_role__isnull=False,
                        hierarchy_role="program",
                        parent_project__isnull=True,
                    )
                    | Q(
                        project_type="technical",
                        hierarchy_role__isnull=False,
                        hierarchy_role="part",
                        parent_project__isnull=False,
                    )
                ),
                name="ck_project_type_hierarchy_consistency",
            ),
        ),
    ]
