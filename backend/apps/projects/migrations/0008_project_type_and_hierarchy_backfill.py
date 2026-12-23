# Additive expand-and-backfill migration: introduces orthogonal `project_type`
# (club | technical) and `hierarchy_role` (standalone | program | part) columns,
# backfills all existing Project rows and in-progress ProjectWizardDraft payloads
# without losing data, and provides a clean reverse backfill for rollback safety.

from django.db import migrations, models

CLUB_UNIT_TYPES = frozenset({"club_department", "club_pole"})


def backfill_project_type_and_hierarchy(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    ProjectWizardDraft = apps.get_model("projects", "ProjectWizardDraft")

    parent_ids = set(
        Project.objects.filter(parent_project_id__isnull=False).values_list(
            "parent_project_id", flat=True
        )
    )

    for proj in Project.objects.select_related("org_unit").all().iterator():
        ou_type = proj.org_unit.type if proj.org_unit_id else None
        project_type = "club" if ou_type in CLUB_UNIT_TYPES else "technical"

        if proj.parent_project_id is not None:
            hierarchy_role = "part"
        elif (
            proj.pk in parent_ids
            or proj.project_kind == "technical_program"
            or proj.category == "formula_student"
        ):
            hierarchy_role = "program"
        else:
            hierarchy_role = "standalone"

        Project.objects.filter(pk=proj.pk).update(
            project_type=project_type,
            hierarchy_role=hierarchy_role,
        )

    # Migrate any in-progress wizard drafts so resumes work seamlessly after cutover.
    for draft in ProjectWizardDraft.objects.filter(status="in_progress").iterator():
        payload = dict(draft.payload or {})
        basics = dict(payload.get("basics") or {})
        if not basics:
            continue
        changed = False
        if "project_type" not in basics:
            legacy_cat = (basics.get("category") or "").strip()
            if legacy_cat == "club_project":
                basics["project_type"] = "club"
            elif legacy_cat:
                basics["project_type"] = "technical"
            else:
                basics["project_type"] = "technical" if draft.workflow_type == "technical" else "club"
            changed = True
        if "hierarchy_role" not in basics:
            legacy_kind = (basics.get("project_kind") or "").strip()
            legacy_cat = (basics.get("category") or "").strip()
            if basics.get("parent_project_id") is not None:
                basics["hierarchy_role"] = "part"
            elif legacy_kind == "technical_program" or legacy_cat == "formula_student":
                basics["hierarchy_role"] = "program"
            else:
                basics["hierarchy_role"] = "standalone"
            changed = True
        if changed:
            payload["basics"] = basics
            ProjectWizardDraft.objects.filter(pk=draft.pk).update(payload=payload)


def reverse_backfill_category_and_kind(apps, schema_editor):
    Project = apps.get_model("projects", "Project")

    for proj in Project.objects.all().iterator():
        if proj.project_type == "club":
            category = "club_project"
            project_kind = "club"
        elif proj.hierarchy_role == "program":
            category = "formula_student"
            project_kind = "technical_program"
        elif proj.hierarchy_role == "part":
            code = (proj.code or "").lower()
            if "ev" in code:
                category = "ev"
            elif "ic" in code:
                category = "ic"
            else:
                category = "complementary_competition"
            project_kind = "technical_part"
        else:
            category = "complementary_competition"
            project_kind = "technical_standalone"

        Project.objects.filter(pk=proj.pk).update(
            category=category,
            project_kind=project_kind,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("projects", "0007_backfill_project_kind_pm_and_departments"),
    ]

    operations = [
        migrations.AddField(
            model_name="project",
            name="project_type",
            field=models.CharField(
                choices=[("club", "Club"), ("technical", "Technical")],
                default="club",
                max_length=20,
                verbose_name="project type",
            ),
        ),
        migrations.AddField(
            model_name="project",
            name="hierarchy_role",
            field=models.CharField(
                choices=[
                    ("standalone", "Standalone"),
                    ("program", "Program"),
                    ("part", "Part"),
                ],
                default="standalone",
                max_length=20,
                verbose_name="hierarchy role",
            ),
        ),
        migrations.AddIndex(
            model_name="project",
            index=models.Index(fields=["project_type"], name="idx_project_type"),
        ),
        migrations.AddIndex(
            model_name="project",
            index=models.Index(fields=["hierarchy_role"], name="idx_project_hierarchy_role"),
        ),
        migrations.RunPython(
            backfill_project_type_and_hierarchy,
            reverse_backfill_category_and_kind,
        ),
    ]
