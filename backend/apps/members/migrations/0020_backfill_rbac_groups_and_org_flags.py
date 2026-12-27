from django.db import migrations


PREDEFINED_GROUPS = (
    "Admins",
    "Department Heads",
    "Project Managers",
    "Members",
    "Ranking Admins",
    "Ranking Config Admins",
    "Ranking Publish Admins",
)

SEEDED_ORG_CODES = frozenset(
    {
        "enp-racing-team",
        "board",
        "executive-bureau",
        "dept-projet",
        "dept-training-industry",
        "dept-media",
        "dept-information-systems",
        "dept-business-projects",
        "dept-operations",
        "fs-team",
        "fs-suspension-steering",
        "fs-chassis-ergonomics",
        "fs-powertrain",
        "fs-aerodynamics",
        "fs-electronics",
        "rov-team",
    }
)

SEEDED_ROLE_CODES = frozenset(
    {
        "board-member",
        "president",
        "vice-president",
        "executive-bureau-member",
        "treasurer",
        "project-manager",
        "business-projects-lead",
        "information-systems-lead",
        "training-industry-lead",
        "operations-lead",
        "lead-journalist",
        "head-of-production",
        "training-coordinator",
        "producer",
        "developer",
        "logistics-coordinator",
        "business-projects-member",
        "club-member",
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
        "ranking-admin",
        "ranking-config-admin",
        "ranking-publish-admin",
    }
)

RANKING_CODE_TO_GROUP = {
    "ranking-admin": "Ranking Admins",
    "ranking-config-admin": "Ranking Config Admins",
    "ranking-publish-admin": "Ranking Publish Admins",
}

ROLE_TYPE_TO_GROUP = {
    "admin": "Admins",
    "head_of_department": "Department Heads",
    "member": "Members",
}

GLOBAL_SCOPE_CODES = frozenset(
    {
        "board-member",
        "president",
        "vice-president",
        "executive-bureau-member",
        "treasurer",
        "ranking-admin",
        "ranking-config-admin",
        "ranking-publish-admin",
    }
)
BRANCH_SCOPE_CODES = frozenset(
    {"team-lead", "chief-engineer", "manufacturing-workshop-lead", "team-manager"}
)


def backfill_forward(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    OrgUnit = apps.get_model("members", "OrgUnit")
    Role = apps.get_model("members", "Role")
    Member = apps.get_model("members", "Member")
    Membership = apps.get_model("members", "Membership")

    groups = {}
    for gname in PREDEFINED_GROUPS:
        grp, _ = Group.objects.get_or_create(name=gname)
        groups[gname] = grp

    # Migrate legacy Project A 'mate-rov' (club_pole) in-place to Project B's 'rov-team' (technical_team).
    if OrgUnit.objects.filter(code="mate-rov").exists() and not OrgUnit.objects.filter(code="rov-team").exists():
        OrgUnit.objects.filter(code="mate-rov").update(
            code="rov-team",
            name="MATE ROV Team",
            type="technical_team",
            is_system_seeded=True,
        )

    # Align Business department display name with Project B canonical seed.
    OrgUnit.objects.filter(
        code="dept-business-projects",
        name="Business Projects Department",
    ).update(name="Business & Innovation Department")

    # Mark canonical seeded org units.
    OrgUnit.objects.filter(code__in=SEEDED_ORG_CODES).update(is_system_seeded=True)

    # Backfill OrgUnit.head_member from active head_of_department memberships where unset.
    for unit in OrgUnit.objects.filter(head_member__isnull=True, is_active=True):
        head_m = (
            Membership.objects.filter(
                org_unit_id=unit.id,
                end_date__isnull=True,
                role__role_type="head_of_department",
            )
            .order_by("id")
            .first()
        )
        if head_m is not None:
            unit.head_member_id = head_m.member_id
            unit.save(update_fields=["head_member"])

    # Backfill Role metadata (is_system_seeded, grants_executive_bureau, permission_group, scope level, team-lead PM).
    for role in Role.objects.all():
        updated = []
        code = role.code or ""
        if code in SEEDED_ROLE_CODES and not role.is_system_seeded:
            role.is_system_seeded = True
            updated.append("is_system_seeded")
        if code == "team-lead" and not role.can_be_project_manager:
            role.can_be_project_manager = True
            updated.append("can_be_project_manager")
        if role.is_leadership and code not in RANKING_CODE_TO_GROUP and not role.grants_executive_bureau:
            role.grants_executive_bureau = True
            updated.append("grants_executive_bureau")
        if role.permission_group_id is None:
            gname = RANKING_CODE_TO_GROUP.get(code, ROLE_TYPE_TO_GROUP.get(role.role_type, "Members"))
            role.permission_group_id = groups[gname].id
            updated.append("permission_group")
        if code in GLOBAL_SCOPE_CODES and role.default_scope_level != "global":
            role.default_scope_level = "global"
            updated.append("default_scope_level")
        elif code in BRANCH_SCOPE_CODES and role.default_scope_level != "branch":
            role.default_scope_level = "branch"
            updated.append("default_scope_level")
        elif code == "project-manager" and role.default_scope_level != "project":
            role.default_scope_level = "project"
            updated.append("default_scope_level")
        if updated:
            role.save(update_fields=updated)

    # Backfill Member.skills JSON list from legacy comma-separated Member.skill.
    for member in Member.objects.exclude(skill="").filter(skills=[]):
        parsed = [part.strip() for part in member.skill.split(",") if part.strip()]
        if parsed:
            member.skills = parsed
            member.save(update_fields=["skills"])


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0019_technical_hierarchy_and_rbac_groups"),
    ]

    operations = [
        migrations.RunPython(backfill_forward, migrations.RunPython.noop),
    ]
