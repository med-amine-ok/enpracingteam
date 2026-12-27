from django.db import migrations
from django.utils import timezone


def _infer_kind(category: str, parent_project_id) -> str:
    if category == "club_project":
        return "club"
    if category == "formula_student":
        return "technical_program"
    if category in ("ic", "ev"):
        return "technical_part"
    if category == "complementary_competition":
        return "technical_part" if parent_project_id is not None else "technical_standalone"
    return "club"


def backfill_projects(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    ProjectMember = apps.get_model("projects", "ProjectMember")
    Membership = apps.get_model("members", "Membership")
    ProjectDepartment = apps.get_model("task_management", "ProjectDepartment")

    today = timezone.localdate()

    # 1. Infer canonical project_kind for all existing projects.
    for proj in Project.objects.all().iterator():
        inferred = _infer_kind(proj.category, proj.parent_project_id)
        if proj.project_kind != inferred:
            Project.objects.filter(pk=proj.pk).update(project_kind=inferred)

    # 2. Bidirectional sync between legacy Project.departments M2M and task_management.ProjectDepartment.
    through_model = Project.departments.through
    for link in through_model.objects.all().iterator():
        ProjectDepartment.objects.get_or_create(
            project_id=link.project_id,
            org_unit_id=link.orgunit_id,
        )
    for pd in ProjectDepartment.objects.all().iterator():
        through_model.objects.get_or_create(
            project_id=pd.project_id,
            orgunit_id=pd.org_unit_id,
        )

    # 3. Ensure every project with a project_manager has a matching active PM ProjectMember row.
    for proj in Project.objects.filter(project_manager_id__isnull=False).iterator():
        ProjectMember.objects.filter(
            project_id=proj.pk, is_project_manager=True, is_active=True
        ).exclude(member_id=proj.project_manager_id).update(is_project_manager=False)

        pm_membership = (
            Membership.objects.filter(
                member_id=proj.project_manager_id,
                org_unit_id=proj.org_unit_id,
                role__can_be_project_manager=True,
                end_date__isnull=True,
            )
            .select_related("role")
            .order_by("id")
            .first()
            or Membership.objects.filter(
                member_id=proj.project_manager_id,
                role__can_be_project_manager=True,
                end_date__isnull=True,
            )
            .select_related("role")
            .order_by("id")
            .first()
        )
        pm_role = pm_membership.role if pm_membership is not None else None

        existing = (
            ProjectMember.objects.filter(
                project_id=proj.pk,
                member_id=proj.project_manager_id,
                is_active=True,
            )
            .order_by("-is_project_manager", "id")
            .first()
        )
        if existing is not None:
            updates = {}
            if not existing.is_project_manager:
                updates["is_project_manager"] = True
            if existing.role_ref_id is None and pm_role is not None:
                updates["role_ref_id"] = pm_role.id
                updates["role"] = pm_role.name
            elif not existing.role:
                updates["role"] = pm_role.name if pm_role is not None else "Project Manager"
            if updates:
                ProjectMember.objects.filter(pk=existing.pk).update(**updates)
        else:
            ProjectMember.objects.create(
                project_id=proj.pk,
                member_id=proj.project_manager_id,
                role_ref_id=pm_role.id if pm_role is not None else None,
                role=pm_role.name if pm_role is not None else "Project Manager",
                scope_type="project",
                is_project_manager=True,
                start_date=today,
                is_active=True,
            )


class Migration(migrations.Migration):

    dependencies = [
        ("projects", "0006_hierarchy_scoped_members_and_wizard"),
        ("members", "0020_backfill_rbac_groups_and_org_flags"),
        ("task_management", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(backfill_projects, migrations.RunPython.noop),
    ]
