"""Idempotent data migration backfilling `OrgUnit.is_team_board` and `Role.capabilities`
for all seeded and existing Program Team Board units/roles."""

from django.db import migrations


SEEDED_ROLE_CAPABILITIES = {
    "board-member": ["system.admin", "governance.bureau_position"],
    "president": ["system.admin", "governance.bureau_position"],
    "vice-president": ["system.admin", "governance.bureau_position"],
    "information-systems-lead": ["system.admin"],
    "treasurer": [
        "finance.manage_accounting",
        "finance.view_all",
        "governance.bureau_position",
        "assistant.manage_sources",
    ],
    "operations-lead": [
        "procurement.approve_operations",
        "procurement.fulfill",
        "sponsorship.manage",
        "inventory.manage",
        "equipment.manage",
    ],
    "logistics-coordinator": [
        "procurement.fulfill",
        "inventory.manage",
        "equipment.manage",
        "sponsorship.manage",
    ],
    "team-lead": ["ranking.team_access"],
    "team-manager": [
        "ranking.team_access",
        "ranking.team_publish",
        "meetings.decide_excuses",
    ],
    "manufacturing-workshop-lead": [
        "equipment.certify",
        "equipment.manage",
        "inventory.manage",
    ],
    "chief-engineer": [],
    "executive-bureau-member": [],
}


def backfill_forward(apps, schema_editor):
    OrgUnit = apps.get_model("members", "OrgUnit")
    Role = apps.get_model("members", "Role")

    # 1. Mark seeded & existing Program Team Board org units (`is_team_board=True`).
    OrgUnit.objects.filter(code="fs-team-board").update(is_team_board=True)
    OrgUnit.objects.filter(
        type="technical_department",
        parent__type="technical_team",
        name__iexact="Team Board",
    ).update(is_team_board=True)

    # 2. Backfill canonical Role.capabilities on seeded roles.
    for code, caps in SEEDED_ROLE_CAPABILITIES.items():
        Role.objects.filter(code=code).update(capabilities=list(caps))

    # 3. Backfill existing dynamically created Program Team Lead & Team Manager roles.
    board_ids = list(OrgUnit.objects.filter(is_team_board=True).values_list("pk", flat=True))
    if board_ids:
        for role in Role.objects.filter(org_unit_id__in=board_ids, role_type="admin"):
            if role.code in SEEDED_ROLE_CAPABILITIES:
                continue
            caps = list(role.capabilities or [])
            name_lower = (role.name or "").strip().lower()
            if role.can_be_project_manager or name_lower == "team lead":
                if "ranking.team_access" not in caps:
                    caps.append("ranking.team_access")
            elif name_lower == "team manager":
                for cap in ("ranking.team_access", "ranking.team_publish", "meetings.decide_excuses"):
                    if cap not in caps:
                        caps.append(cap)
            if caps != list(role.capabilities or []):
                role.capabilities = caps
                role.save(update_fields=["capabilities"])


def backfill_reverse(apps, schema_editor):
    OrgUnit = apps.get_model("members", "OrgUnit")
    Role = apps.get_model("members", "Role")
    OrgUnit.objects.filter(is_team_board=True).update(is_team_board=False)
    Role.objects.exclude(capabilities=[]).update(capabilities=[])


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0023_member_token_version_orgunit_is_team_board_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_forward, backfill_reverse),
    ]
