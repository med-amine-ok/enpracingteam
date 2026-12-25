from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count, Q

from apps.members.models import Member, MemberRoleType, Membership, OrgUnit, OrgUnitType, Role

SEEDS = [
    "seed_org_units",
    "seed_roles",
    "seed_lifecycle_steps",
    "seed_members",
    "sync_group",
    "seed_task_management",
    "seed_projects",
    "seed_subsystems",
    "seed_budget",
    "seed_bom_templates",
    "seed_project_boms",
]


class Command(BaseCommand):
    help = "Run every seed in the right order, then verify the result (safe to re-run)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--verify",
            action="store_true",
            help="Run verification checks only (read-only), without modifying seeded data.",
        )

    def handle(self, *args, **options):
        if options["verify"]:
            self.stdout.write(self.style.MIGRATE_HEADING("\n== verification (read-only) =="))
            problems = self._verify()
            if problems:
                raise CommandError("Seed verification failed:\n  - " + "\n  - ".join(problems))
            self._print_summary()
            return

        with transaction.atomic():  # if the verification fails, nothing is saved
            for name in SEEDS:
                self.stdout.write(self.style.MIGRATE_HEADING(f"\n== {name} =="))
                call_command(name, stdout=self.stdout, stderr=self.stderr)

            self.stdout.write(self.style.MIGRATE_HEADING("\n== verification =="))
            problems = self._verify()
            if problems:
                raise CommandError(
                    "Seed verification failed, nothing was saved:\n  - " + "\n  - ".join(problems)
                )

        self._print_summary()

    def _print_summary(self):
        from apps.bom.models import BomDocument, BomTemplate
        from apps.finance.models import BudgetBlock, BudgetItem
        from apps.projects.models import Project
        from apps.subsystems.models import MemberSubsystem, Subsystem

        active = Membership.objects.filter(end_date__isnull=True)
        on_bureau = active.filter(org_unit__code="executive-bureau").count()
        projects_count = Project.objects.filter(code__isnull=False).exclude(code__startswith="demo-").count()
        subsystems_count = Subsystem.objects.filter(code__isnull=False).exclude(code__startswith="demo-").count()
        assignments_count = (
            MemberSubsystem.objects.filter(end_date__isnull=True, subsystem__code__isnull=False)
            .exclude(subsystem__code__startswith="demo-")
            .count()
        )
        blocks_count = BudgetBlock.objects.count()
        budget_items_count = BudgetItem.objects.count()
        bom_templates_count = BomTemplate.objects.filter(is_system_seeded=True).count()
        bom_docs_count = BomDocument.objects.filter(
            code__in=("ic-2027-bom", "ev-2027-bom", "rov-2027-bom")
        ).count()
        self.stdout.write(self.style.SUCCESS(
            f"OK: {OrgUnit.objects.filter(is_active=True).count()} org units, "
            f"{Role.objects.count()} roles, "
            f"{Member.objects.filter(code__isnull=False).count()} members, "
            f"{active.count()} active memberships ({on_bureau} on the Executive Bureau), "
            f"{projects_count} canonical projects, "
            f"{subsystems_count} canonical subsystems ({assignments_count} active assignments), "
            f"{blocks_count} budget blocks ({budget_items_count} budget items), "
            f"{bom_templates_count} BOM templates, {bom_docs_count} canonical BOMs."
        ))

    def _verify(self):
        problems = []
        seeded = Member.objects.filter(code__isnull=False)

        # 1. Every seeded member has exactly one active primary membership.
        bad = seeded.annotate(
            primaries=Count(
                "memberships",
                filter=Q(memberships__end_date__isnull=True, memberships__is_primary=True),
            )
        ).exclude(primaries=1)
        problems += [f"{m} has {m.primaries} active primary memberships" for m in bad]

        # 2. Every seeded department head (club or FS) is on the Executive Bureau.
        active = Membership.objects.filter(end_date__isnull=True, member__code__isnull=False)
        heads = set(
            active.filter(role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT)
            .values_list("member_id", flat=True)
        )
        on_bureau = set(
            active.filter(org_unit__code="executive-bureau").values_list("member_id", flat=True)
        )
        problems += [
            f"{m} is a department head but not on the Executive Bureau"
            for m in Member.objects.filter(id__in=heads - on_bureau)
        ]

        # 3. Scoring formula version v1.0 must exist and be current.
        from apps.task_management.models import FormulaVersion

        if not FormulaVersion.objects.filter(code="v1.0", is_current=True).exists():
            problems.append("Formula version v1.0 is not seeded or not marked current")

        # 4. Ranking roles must exist as non-leadership MEMBER roles (strict isolation).
        for code in ("ranking-admin", "ranking-config-admin", "ranking-publish-admin"):
            role = Role.objects.filter(code=code).first()
            if role is None:
                problems.append(f"Role '{code}' is not seeded")
            elif role.is_leadership or role.grants_executive_bureau or role.role_type != MemberRoleType.MEMBER:
                problems.append(
                    f"Role '{code}' must have role_type='member', is_leadership=False, grants_executive_bureau=False"
                )

        # 5. All 7 predefined Django Groups must exist with permissions, and Department Heads must have members.
        expected_groups = {
            "Admins": 1,
            "Department Heads": 20,
            "Project Managers": 15,
            "Members": 10,
            "Ranking Admins": 4,
            "Ranking Config Admins": 2,
            "Ranking Publish Admins": 1,
        }
        for gname, expected_count in expected_groups.items():
            group = Group.objects.filter(name=gname).first()
            if group is None:
                problems.append(f"Django Group '{gname}' is not seeded")
            elif group.permissions.count() < expected_count:
                problems.append(
                    f"Django Group '{gname}' has {group.permissions.count()} perms (expected at least {expected_count})"
                )

        dept_heads_group = Group.objects.filter(name="Department Heads").first()
        if dept_heads_group is not None and not dept_heads_group.user_set.exists():
            problems.append("Django Group 'Department Heads' has 0 members")

        # 6. Technical team hierarchy & PM eligibility invariants.
        misplaced_teams = OrgUnit.objects.filter(
            is_active=True, type=OrgUnitType.TECHNICAL_TEAM
        ).exclude(parent__code="dept-projet")
        if misplaced_teams.exists():
            problems.append(
                f"{misplaced_teams.count()} technical team OrgUnit(s) do not have 'dept-projet' as parent"
            )

        team_lead_role = Role.objects.filter(code="team-lead").first()
        if team_lead_role is None or not team_lead_role.can_be_project_manager:
            problems.append("Role 'team-lead' must exist with can_be_project_manager=True")

        # 7. Canonical project hierarchy, participating departments, and PM ProjectMember parity.
        from apps.projects.models import Project, ProjectHierarchyRole, ProjectMember, ProjectType
        from apps.task_management.models import ProjectDepartment

        fs_prog = Project.objects.filter(code="fs-2027").first()
        if (
            fs_prog is None
            or fs_prog.project_type != ProjectType.TECHNICAL
            or fs_prog.hierarchy_role != ProjectHierarchyRole.PROGRAM
        ):
            problems.append(
                "Canonical program project 'fs-2027' must exist with project_type='technical' and hierarchy_role='program'"
            )
        else:
            fs_board = OrgUnit.objects.filter(code="fs-team-board", is_active=True).first()
            if fs_board is None or fs_board.type != OrgUnitType.TECHNICAL_DEPARTMENT:
                problems.append(
                    "Canonical OrgUnit 'fs-team-board' (Team Board) must exist as an active 'technical_department'"
                )
            for child_code, expected_depts in (("ic-2027", 6), ("ev-2027", 2)):
                child = Project.objects.filter(code=child_code).first()
                if child is None or child.parent_project_id != fs_prog.id:
                    problems.append(f"Canonical project '{child_code}' must have parent_project='fs-2027'")
                elif (
                    child.project_type != ProjectType.TECHNICAL
                    or child.hierarchy_role != ProjectHierarchyRole.PART
                ):
                    problems.append(
                        f"Canonical project '{child_code}' must have project_type='technical' and hierarchy_role='part'"
                    )
                else:
                    pd_count = ProjectDepartment.objects.filter(project=child).count()
                    if pd_count < expected_depts:
                        problems.append(
                            f"Project '{child_code}' has {pd_count} ProjectDepartment(s) (expected at least {expected_depts})"
                        )
                    if fs_board is not None and not ProjectDepartment.objects.filter(
                        project=child, org_unit=fs_board
                    ).exists():
                        problems.append(
                            f"Project '{child_code}' must include Team Board ('fs-team-board') as a participating department"
                        )
        rov_proj = Project.objects.filter(code="rov-2027").first()
        if (
            rov_proj is None
            or rov_proj.project_type != ProjectType.TECHNICAL
            or rov_proj.hierarchy_role != ProjectHierarchyRole.PROGRAM
            or rov_proj.parent_project_id is not None
        ):
            problems.append(
                "Canonical project 'rov-2027' must exist with project_type='technical', hierarchy_role='program', and no parent_project"
            )
        invalid_club_hierarchy = Project.objects.filter(
            project_type=ProjectType.CLUB
        ).exclude(hierarchy_role__isnull=True)
        if invalid_club_hierarchy.exists():
            problems.append(
                f"{invalid_club_hierarchy.count()} club project(s) have a non-null hierarchy_role"
            )

        for pcode in ("fs-2027", "ic-2027", "ev-2027", "rov-2027"):
            proj = Project.objects.filter(code=pcode).first()
            if proj and proj.project_manager_id is not None:
                if not ProjectMember.objects.filter(
                    project=proj, member_id=proj.project_manager_id, is_project_manager=True, is_active=True
                ).exists():
                    problems.append(
                        f"Project '{pcode}' is missing an active ProjectMember(is_project_manager=True) row"
                    )

        # 8. Canonical Formula Student subsystems, lifecycle step counts, status history, and assignments.
        from apps.subsystems.models import (
            MemberLevel as SubMemberLevel,
            MemberSubsystem,
            Subsystem,
            SubsystemStatusHistory,
            SubsystemStepProgress,
        )

        canonical_subs = Subsystem.objects.filter(code__isnull=False).exclude(code__startswith="demo-")
        if canonical_subs.count() < 24:
            problems.append(f"Expected at least 24 canonical subsystems, found {canonical_subs.count()}")

        ic_subs = canonical_subs.filter(project__code="ic-2027")
        ev_subs = canonical_subs.filter(project__code="ev-2027")
        if ic_subs.count() < 15:
            problems.append(f"Project 'ic-2027' has {ic_subs.count()} canonical subsystems (expected 15)")
        if ev_subs.count() < 9:
            problems.append(f"Project 'ev-2027' has {ev_subs.count()} canonical subsystems (expected 9)")

        for sub in ic_subs:
            cnt = SubsystemStepProgress.objects.filter(subsystem=sub).count()
            if cnt < 7:
                problems.append(f"IC subsystem '{sub.code}' has {cnt} lifecycle steps (expected 7)")
        for sub in ev_subs:
            cnt = SubsystemStepProgress.objects.filter(subsystem=sub).count()
            if cnt < 4:
                problems.append(f"EV subsystem '{sub.code}' has {cnt} lifecycle steps (expected 4)")

        no_hist = canonical_subs.exclude(
            id__in=SubsystemStatusHistory.objects.values("subsystem_id")
        ).count()
        if no_hist:
            problems.append(f"{no_hist} canonical subsystem(s) are missing an initial SubsystemStatusHistory row")

        hani_assigned = MemberSubsystem.objects.filter(
            subsystem__code="ev-hv-wiring-harness",
            member__code="chikhar-hani-sofiane",
            member_level=SubMemberLevel.MAIN,
            end_date__isnull=True,
        ).exists()
        if not hani_assigned:
            problems.append(
                "Expected active MAIN assignment for 'chikhar-hani-sofiane' on 'ev-hv-wiring-harness'"
            )

        # 9. Canonical 2027 Detailed Budget blocks and project links. Their items come from the team's
        # workbook, which is never committed: without it, an empty budget is the expected result.
        from apps.finance.models import BudgetBlock, BudgetBlockCode, BudgetItem
        from apps.finance.services.xlsx_importer import default_xlsx_path

        has_workbook = default_xlsx_path().is_file()
        for bcode, expected_proj_code in (
            (BudgetBlockCode.FS_IC_EV, "fs-2027"),
            (BudgetBlockCode.MATE_ROV, "rov-2027"),
        ):
            blk = BudgetBlock.objects.select_related("project").filter(code=bcode).first()
            if blk is None:
                problems.append(f"Canonical BudgetBlock '{bcode}' is not seeded")
            elif blk.project is None or blk.project.code != expected_proj_code:
                problems.append(
                    f"BudgetBlock '{bcode}' must link to project '{expected_proj_code}'"
                )
            elif has_workbook and not BudgetItem.objects.filter(block=blk).exists():
                problems.append(f"BudgetBlock '{bcode}' has 0 seeded BudgetItem rows")

        # 10. Canonical BOM templates, starter rates, and project r1 BOMs. The IC BOM comes from a PDF of
        # documentation/ (absent from the production image), the parts of the two others from the workbook.
        from apps.bom.management.commands.seed_project_boms import DEFAULT_IC_PDF_PATH
        from apps.bom.models import BomDocument, BomLine, BomRateCatalogItem, BomTemplate

        for tpl_code in ("fs_cost_bom_v1", "generic_bom_v1"):
            if not BomTemplate.objects.filter(code=tpl_code, is_active=True).exists():
                problems.append(f"Canonical BomTemplate '{tpl_code}' is not seeded")
        if BomRateCatalogItem.objects.filter(project__isnull=True, is_active=True).count() < 12:
            problems.append("Expected at least 12 global starter BomRateCatalogItem rows")
        for proj_code, bom_code, has_source in (
            ("ic-2027", "ic-2027-bom", DEFAULT_IC_PDF_PATH.is_file()),
            ("ev-2027", "ev-2027-bom", has_workbook),
            ("rov-2027", "rov-2027-bom", has_workbook),
        ):
            doc = BomDocument.objects.filter(
                project__code=proj_code, code=bom_code, revision_number=1
            ).first()
            if doc is None:
                if bom_code == "ic-2027-bom" and not has_source:
                    continue
                problems.append(f"Canonical BomDocument '{bom_code}' (r1) for '{proj_code}' is not seeded")
            elif has_source and not BomLine.objects.filter(assembly__section__bom=doc).exists():
                problems.append(f"Canonical BomDocument '{bom_code}' has 0 seeded BomLine rows")

        return problems
