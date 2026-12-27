# Generated manually for clean, reversible elimination of legacy fs_team / fs_department / RoleScope.FS_TEAM.
from collections import defaultdict
import copy

from django.db import migrations, models
from django.db.models import Q


ORG_UNIT_TYPE_CHOICES = [
    ("root", "ENP Racing Team"),
    ("governing_body", "Governing body"),
    ("club_department", "Club department"),
    ("club_pole", "Club pole"),
    ("technical_team", "Technical project team"),
    ("technical_department", "Technical project department"),
]

ROLE_SCOPE_CHOICES = [
    ("club", "Club"),
    ("technical", "Technical"),
]

VALID_ORG_UNIT_TYPES = [choice[0] for choice in ORG_UNIT_TYPE_CHOICES]
VALID_ROLE_SCOPES = [choice[0] for choice in ROLE_SCOPE_CHOICES]

CANONICAL_FS_ROLE_CODES = frozenset(
    {
        "team-lead",
        "chief-engineer",
        "manufacturing-workshop-lead",
        "team-manager",
        "suspension-steering-lead-engineer",
        "chassis-ergonomics-lead-engineer",
        "powertrain-lead-engineer",
        "aerodynamics-lead-engineer",
        "electronics-lead-engineer",
        "suspension-steering-engineer",
        "chassis-ergonomics-engineer",
        "powertrain-engineer",
        "aerodynamics-engineer",
        "electronics-engineer",
        "fs-member",
    }
)


def _normalize_draft_payload(payload: dict) -> tuple[dict, bool]:
    """Normalize legacy fs_team / fs_department / technical_project values inside open wizard drafts."""
    if not isinstance(payload, dict):
        return payload, False
    updated = copy.deepcopy(payload)
    changed = False

    org_step = updated.get("org_structure")
    if isinstance(org_step, dict):
        new_org = org_step.get("new_org_unit")
        if isinstance(new_org, dict):
            if new_org.get("type") == "fs_team":
                new_org["type"] = "technical_team"
                changed = True
            elif new_org.get("type") == "fs_department":
                new_org["type"] = "technical_department"
                changed = True

    child_depts = updated.get("child_departments")
    if isinstance(child_depts, dict):
        for dspec in child_depts.get("new_departments") or []:
            if isinstance(dspec, dict) and dspec.get("type") == "fs_department":
                dspec["type"] = "technical_department"
                changed = True

    roles_step = updated.get("roles")
    if isinstance(roles_step, dict):
        for rspec in roles_step.get("new_roles") or []:
            if isinstance(rspec, dict) and rspec.get("scope") in ("fs_team", "technical_project"):
                rspec["scope"] = "technical"
                changed = True

    return updated, changed


def forward_unify(apps, schema_editor):
    db_alias = schema_editor.connection.alias
    OrgUnit = apps.get_model("members", "OrgUnit")
    Role = apps.get_model("members", "Role")
    Membership = apps.get_model("members", "Membership")
    ProjectMember = apps.get_model("projects", "ProjectMember")
    ProjectWizardDraft = apps.get_model("projects", "ProjectWizardDraft")

    # 1. Unify OrgUnit types: fs_team -> technical_team, fs_department -> technical_department.
    OrgUnit.objects.using(db_alias).filter(type="fs_team").update(type="technical_team")
    OrgUnit.objects.using(db_alias).filter(type="fs_department").update(type="technical_department")

    # 2. Collision-safe catalog Role scope unification (protects uq_role_catalog_lower_name_scope).
    catalog_tech_roles = list(
        Role.objects.using(db_alias)
        .filter(project__isnull=True, scope__in=("fs_team", "technical_project"))
        .order_by("-is_system_seeded", "pk")
    )
    by_lower_name = defaultdict(list)
    for role in catalog_tech_roles:
        by_lower_name[(role.name or "").lower()].append(role)

    for _lower_name, group in by_lower_name.items():
        if len(group) <= 1:
            continue
        keeper = group[0]
        for dup in group[1:]:
            # Re-point Membership references without violating uniqueness constraints.
            for mship in Membership.objects.using(db_alias).filter(role_id=dup.pk):
                has_exact = Membership.objects.using(db_alias).filter(
                    member_id=mship.member_id,
                    org_unit_id=mship.org_unit_id,
                    role_id=keeper.pk,
                    start_date=mship.start_date,
                ).exists()
                has_active = mship.end_date is None and Membership.objects.using(db_alias).filter(
                    member_id=mship.member_id,
                    org_unit_id=mship.org_unit_id,
                    role_id=keeper.pk,
                    end_date__isnull=True,
                ).exists()
                if has_exact or has_active:
                    mship.delete()
                else:
                    mship.role_id = keeper.pk
                    mship.save(update_fields=["role"])

            # Re-point ProjectMember references without violating active uniqueness constraint.
            for pm in ProjectMember.objects.using(db_alias).filter(role_ref_id=dup.pk):
                has_active_pm = pm.is_active and ProjectMember.objects.using(db_alias).filter(
                    project_id=pm.project_id,
                    member_id=pm.member_id,
                    role_ref_id=keeper.pk,
                    org_unit_id=pm.org_unit_id,
                    subsystem_id=pm.subsystem_id,
                    is_active=True,
                ).exists()
                if has_active_pm:
                    pm.delete()
                else:
                    pm.role_ref_id = keeper.pk
                    pm.save(update_fields=["role_ref"])

            dup.delete()

    Role.objects.using(db_alias).filter(scope__in=("fs_team", "technical_project")).update(
        scope="technical"
    )

    # 3. Normalize open ProjectWizardDraft JSON payloads.
    for draft in ProjectWizardDraft.objects.using(db_alias).filter(status="draft"):
        new_payload, changed = _normalize_draft_payload(draft.payload)
        if changed:
            draft.payload = new_payload
            draft.save(update_fields=["payload"])


def reverse_unify(apps, schema_editor):
    db_alias = schema_editor.connection.alias
    OrgUnit = apps.get_model("members", "OrgUnit")
    Role = apps.get_model("members", "Role")

    fs_team = OrgUnit.objects.using(db_alias).filter(code="fs-team").first()
    if fs_team is not None:
        OrgUnit.objects.using(db_alias).filter(pk=fs_team.pk).update(type="fs_team")
        OrgUnit.objects.using(db_alias).filter(
            parent_id=fs_team.pk, type="technical_department"
        ).update(type="fs_department")

    Role.objects.using(db_alias).filter(
        scope="technical", code__in=CANONICAL_FS_ROLE_CODES
    ).update(scope="fs_team")
    Role.objects.using(db_alias).filter(scope="technical").update(scope="technical_project")


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0021_role_org_unit_role_subsystem_role_idx_role_org_unit_and_more"),
        ("projects", "0011_remove_standalone_hierarchy_role"),
    ]

    operations = [
        migrations.RunPython(forward_unify, reverse_unify),
        migrations.AlterField(
            model_name="orgunit",
            name="type",
            field=models.CharField(
                choices=ORG_UNIT_TYPE_CHOICES,
                max_length=30,
                verbose_name="type",
            ),
        ),
        migrations.AlterField(
            model_name="role",
            name="scope",
            field=models.CharField(
                choices=ROLE_SCOPE_CHOICES,
                max_length=20,
                verbose_name="scope",
            ),
        ),
        migrations.AddConstraint(
            model_name="orgunit",
            constraint=models.CheckConstraint(
                condition=Q(type__in=VALID_ORG_UNIT_TYPES),
                name="ck_org_unit_valid_type",
            ),
        ),
        migrations.AddConstraint(
            model_name="role",
            constraint=models.CheckConstraint(
                condition=Q(scope__in=VALID_ROLE_SCOPES),
                name="ck_role_valid_scope",
            ),
        ),
    ]
