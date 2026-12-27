from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import ProtectedError

from apps.members.models import MemberRoleType, Role, RoleCapability, RoleScope, RoleScopeLevel
from apps.members.services import RANKING_CODE_TO_GROUP, ROLE_TYPE_TO_GROUP

CLUB = RoleScope.CLUB
TECH = RoleScope.TECHNICAL
ADMIN = MemberRoleType.ADMIN
HEAD = MemberRoleType.HEAD_OF_DEPARTMENT
MEMBER = MemberRoleType.MEMBER
GLOBAL = RoleScopeLevel.GLOBAL
BRANCH = RoleScopeLevel.BRANCH
PROJECT = RoleScopeLevel.PROJECT
DEPT = RoleScopeLevel.DEPARTMENT
CAP = RoleCapability


def role(code, name, scope, role_type, leadership=False, pm=False, scope_level=DEPT, aliases=(), capabilities=()):
    """code = stable identity (never change it). name = display name (change freely)."""
    return {
        "code": code,
        "name": name,
        "scope": scope,
        "role_type": role_type,
        "is_leadership": leadership,
        "can_be_project_manager": pm,
        "default_scope_level": scope_level,
        "capabilities": list(capabilities),
        "aliases": list(aliases),
    }


# ------------------------------------------------------------------
# THE CANONICAL ROLES (Project B / ENPRacingTeam101 source of truth,
# plus club-member & fs-member referenced by seed_members, and unused ERP
# catalog roles president/vice-president/treasurer for Finance & Board UI).
# ------------------------------------------------------------------
ROLES = [
    # --- Governing bodies ---
    role("board-member", "Board Member", CLUB, ADMIN, leadership=True, scope_level=GLOBAL,
         capabilities=(CAP.SYSTEM_ADMIN, CAP.GOVERNANCE_BUREAU_POSITION)),
    role("president", "President", CLUB, ADMIN, leadership=True, scope_level=GLOBAL,
         capabilities=(CAP.SYSTEM_ADMIN, CAP.GOVERNANCE_BUREAU_POSITION)),
    role("vice-president", "Vice-President", CLUB, ADMIN, leadership=True, scope_level=GLOBAL,
         capabilities=(CAP.SYSTEM_ADMIN, CAP.GOVERNANCE_BUREAU_POSITION)),
    role("executive-bureau-member", "Executive Bureau Member", CLUB, ADMIN, leadership=True, scope_level=GLOBAL),
    role("treasurer", "Treasurer", CLUB, ADMIN, leadership=True, scope_level=GLOBAL,
         capabilities=(
             CAP.FINANCE_MANAGE_ACCOUNTING,
             CAP.FINANCE_VIEW_ALL,
             CAP.GOVERNANCE_BUREAU_POSITION,
             CAP.ASSISTANT_MANAGE_SOURCES,
         )),

    # --- Club departments: leadership ---
    role("project-manager", "Project Manager", CLUB, HEAD, leadership=True, pm=True, scope_level=PROJECT),
    role("business-projects-lead", "Business Projects Lead", CLUB, HEAD, leadership=True, scope_level=DEPT),
    role("information-systems-lead", "Information Systems Lead", CLUB, HEAD, leadership=True, scope_level=DEPT,
         capabilities=(CAP.SYSTEM_ADMIN,)),
    role("training-industry-lead", "Training & Industry Lead", CLUB, HEAD, leadership=True, scope_level=DEPT),
    role("operations-lead", "Operations Lead", CLUB, HEAD, leadership=True, scope_level=DEPT,
         capabilities=(
             CAP.PROCUREMENT_APPROVE_OPERATIONS,
             CAP.PROCUREMENT_FULFILL,
             CAP.SPONSORSHIP_MANAGE,
             CAP.INVENTORY_MANAGE,
             CAP.EQUIPMENT_MANAGE,
         )),
    role("lead-journalist", "Lead Journalist", CLUB, HEAD, leadership=True, scope_level=DEPT),
    role("head-of-production", "Head of Production", CLUB, HEAD, leadership=True, scope_level=DEPT),

    # --- Club departments: functional titles ---
    role("training-coordinator", "Training Coordinator", CLUB, MEMBER, aliases=["Coordinator"]),
    role("producer", "Producer", CLUB, MEMBER),
    role("developer", "Developer", CLUB, MEMBER, aliases=["ERP Developer"]),
    role("logistics-coordinator", "Logistics Coordinator", CLUB, MEMBER,
         capabilities=(
             CAP.PROCUREMENT_FULFILL,
             CAP.INVENTORY_MANAGE,
             CAP.EQUIPMENT_MANAGE,
             CAP.SPONSORSHIP_MANAGE,
         )),
    role("business-projects-member", "Business Projects Member", CLUB, MEMBER,
         aliases=["Buisness projects Member ", "Buisness projects Member"]),
    role("club-member", "Member", CLUB, MEMBER),

    # --- Technical team leadership (Team Board) ---
    role("team-lead", "Team Lead", TECH, ADMIN, leadership=True, pm=True, scope_level=BRANCH,
         capabilities=(CAP.RANKING_TEAM_ACCESS,)),
    role("chief-engineer", "Chief Engineer", TECH, ADMIN, leadership=True, scope_level=BRANCH),
    role("manufacturing-workshop-lead", "Manufacturing & Workshop Lead", TECH, ADMIN, leadership=True, scope_level=BRANCH,
         capabilities=(CAP.EQUIPMENT_CERTIFY, CAP.EQUIPMENT_MANAGE, CAP.INVENTORY_MANAGE)),
    role("team-manager", "Team Manager", TECH, ADMIN, leadership=True, scope_level=BRANCH,
         capabilities=(CAP.RANKING_TEAM_ACCESS, CAP.RANKING_TEAM_PUBLISH, CAP.MEETINGS_DECIDE_EXCUSES)),

    # --- Technical departments: leadership ---
    role("suspension-steering-lead-engineer", "Suspension & Steering Lead Engineer", TECH, HEAD, leadership=True),
    role("chassis-ergonomics-lead-engineer", "Chassis & Ergonomics Lead Engineer", TECH, HEAD, leadership=True),
    role("powertrain-lead-engineer", "Powertrain Lead Engineer", TECH, HEAD, leadership=True),
    role("aerodynamics-lead-engineer", "Aerodynamics Lead Engineer", TECH, HEAD, leadership=True),
    role("electronics-lead-engineer", "Electronics Lead Engineer", TECH, HEAD, leadership=True),

    # --- Technical departments: members ---
    role("suspension-steering-engineer", "Suspension & Steering Engineer", TECH, MEMBER),
    role("chassis-ergonomics-engineer", "Chassis & Ergonomics Engineer", TECH, MEMBER),
    role("powertrain-engineer", "Powertrain Engineer", TECH, MEMBER),
    role("aerodynamics-engineer", "Aerodynamics Engineer", TECH, MEMBER),
    role("electronics-engineer", "Electronics Engineer", TECH, MEMBER),
    role("fs-member", "Member", TECH, MEMBER),

    # --- Ranking administration (non-leadership; isolated ranking lane) ---
    role("ranking-admin", "Ranking Administrator", CLUB, MEMBER, leadership=False, scope_level=GLOBAL),
    role("ranking-config-admin", "Ranking Configuration Administrator", CLUB, MEMBER, leadership=False, scope_level=GLOBAL),
    role("ranking-publish-admin", "Ranking Publication Administrator", CLUB, MEMBER, leadership=False, scope_level=GLOBAL),
]

FIELDS = [
    "code",
    "name",
    "scope",
    "role_type",
    "is_leadership",
    "can_be_project_manager",
    "default_scope_level",
    "capabilities",
]


class Command(BaseCommand):
    help = "Sync roles with the canonical ROLES list (safe to re-run)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--prune",
            action="store_true",
            help="Explicitly prune obsolete system-seeded roles not listed in ROLES.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        codes = [r["code"] for r in ROLES]
        if len(codes) != len(set(codes)):
            raise CommandError("Duplicate role code in ROLES.")

        for spec in ROLES:
            self._sync(spec)
        self._prune(set(codes), force_prune=bool(options.get("prune")))

        unmanaged = Role.objects.filter(code__isnull=True)
        if unmanaged.exists():
            names = ", ".join(str(r) for r in unmanaged)
            self.stdout.write(self.style.WARNING(f"  not managed by the seed (no code): {names}"))

        self.stdout.write(self.style.SUCCESS(f"Done. {Role.objects.count()} roles."))

    def _sync(self, spec):
        obj = Role.objects.filter(code=spec["code"]).first()

        if obj is None:
            names = [spec["name"], *spec["aliases"]]
            obj = (
                Role.objects.filter(code__isnull=True, project__isnull=True, scope=spec["scope"], name__in=names)
                .order_by("id")
                .first()
            )

        group_name = RANKING_CODE_TO_GROUP.get(
            spec["code"], ROLE_TYPE_TO_GROUP.get(spec["role_type"], "Members")
        )
        perm_group, _ = Group.objects.get_or_create(name=group_name)

        if obj is None:
            create_kwargs = {f: spec[f] for f in FIELDS}
            create_kwargs["is_system_seeded"] = True
            create_kwargs["grants_executive_bureau"] = spec["is_leadership"]
            create_kwargs["permission_group"] = perm_group
            Role.objects.create(**create_kwargs)
            self.stdout.write(f"  created: {spec['name']} ({spec['scope']})")
            return

        updates = {f: spec[f] for f in FIELDS if getattr(obj, f) != spec[f]}
        if not obj.is_system_seeded:
            updates["is_system_seeded"] = True
        if obj.grants_executive_bureau != spec["is_leadership"]:
            updates["grants_executive_bureau"] = spec["is_leadership"]
        if obj.permission_group_id != perm_group.id:
            updates["permission_group"] = perm_group
        if updates:
            for f, v in updates.items():
                setattr(obj, f, v)
            obj.save()
            self.stdout.write(f"  updated: {spec['name']} ({', '.join(updates)})")

    def _prune(self, kept_codes, *, force_prune: bool = False):
        """
        Safely prune obsolete *system-seeded* roles removed from ROLES.
        Never deletes admin-created or project-specific roles (is_system_seeded=False).
        """
        qs = Role.objects.filter(is_system_seeded=True, code__isnull=False).exclude(code__in=kept_codes)
        if not force_prune and not qs.exists():
            return
        for obj in qs:
            try:
                with transaction.atomic():
                    obj.delete()
                self.stdout.write(f"  removed: {obj}")
            except ProtectedError:
                self.stdout.write(self.style.WARNING(f"  in use, kept: {obj}"))
