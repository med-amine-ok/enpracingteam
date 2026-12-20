from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import ProtectedError

from apps.members.models import MemberRoleType, Role, RoleScope, RoleScopeLevel
from apps.members.services import RANKING_CODE_TO_GROUP, ROLE_TYPE_TO_GROUP

CLUB = RoleScope.CLUB
FS = RoleScope.FS_TEAM
ADMIN = MemberRoleType.ADMIN
HEAD = MemberRoleType.HEAD_OF_DEPARTMENT
MEMBER = MemberRoleType.MEMBER
GLOBAL = RoleScopeLevel.GLOBAL
BRANCH = RoleScopeLevel.BRANCH
PROJECT = RoleScopeLevel.PROJECT
DEPT = RoleScopeLevel.DEPARTMENT


def role(code, name, scope, role_type, leadership=False, pm=False, scope_level=DEPT, aliases=()):
    """code = stable identity (never change it). name = display name (change freely)."""
    return {
        "code": code,
        "name": name,
        "scope": scope,
        "role_type": role_type,
        "is_leadership": leadership,
        "can_be_project_manager": pm,
        "default_scope_level": scope_level,
        "aliases": list(aliases),
    }


# ------------------------------------------------------------------
# THE CANONICAL ROLES (Project B / ENPRacingTeam101 source of truth,
# plus club-member & fs-member referenced by seed_members, and unused ERP
# catalog roles president/vice-president/treasurer for Finance & Board UI).
# ------------------------------------------------------------------
ROLES = [
    # --- Governing bodies ---
    role("board-member", "Board Member", CLUB, ADMIN, leadership=True, scope_level=GLOBAL),
    role("president", "President", CLUB, ADMIN, leadership=True, scope_level=GLOBAL),
    role("vice-president", "Vice-President", CLUB, ADMIN, leadership=True, scope_level=GLOBAL),
    role("executive-bureau-member", "Executive Bureau Member", CLUB, ADMIN, leadership=True, scope_level=GLOBAL),
    role("treasurer", "Treasurer", CLUB, ADMIN, leadership=True, scope_level=GLOBAL),

    # --- Club departments: leadership ---
    role("project-manager", "Project Manager", CLUB, HEAD, leadership=True, pm=True, scope_level=PROJECT),
    role("business-projects-lead", "Business Projects Lead", CLUB, HEAD, leadership=True, scope_level=DEPT),
    role("information-systems-lead", "Information Systems Lead", CLUB, HEAD, leadership=True, scope_level=DEPT),
    role("training-industry-lead", "Training & Industry Lead", CLUB, HEAD, leadership=True, scope_level=DEPT),
    role("operations-lead", "Operations Lead", CLUB, HEAD, leadership=True, scope_level=DEPT),
    role("lead-journalist", "Lead Journalist", CLUB, HEAD, leadership=True, scope_level=DEPT),
    role("head-of-production", "Head of Production", CLUB, HEAD, leadership=True, scope_level=DEPT),

    # --- Club departments: functional titles ---
    role("training-coordinator", "Training Coordinator", CLUB, MEMBER, aliases=["Coordinator"]),
    role("producer", "Producer", CLUB, MEMBER),
    role("developer", "Developer", CLUB, MEMBER, aliases=["ERP Developer"]),
    role("logistics-coordinator", "Logistics Coordinator", CLUB, MEMBER),
    role("business-projects-member", "Business Projects Member", CLUB, MEMBER,
         aliases=["Buisness projects Member ", "Buisness projects Member"]),
    role("club-member", "Member", CLUB, MEMBER),

    # --- Formula Student team leadership (Team Board) ---
    role("team-lead", "Team Lead", FS, ADMIN, leadership=True, pm=True, scope_level=BRANCH),
    role("chief-engineer", "Chief Engineer", FS, ADMIN, leadership=True, scope_level=BRANCH),
    role("manufacturing-workshop-lead", "Manufacturing & Workshop Lead", FS, ADMIN, leadership=True, scope_level=BRANCH),
    role("team-manager", "Team Manager", FS, ADMIN, leadership=True, scope_level=BRANCH),

    # --- Formula Student technical departments: leadership ---
    role("suspension-steering-lead-engineer", "Suspension & Steering Lead Engineer", FS, HEAD, leadership=True),
    role("chassis-ergonomics-lead-engineer", "Chassis & Ergonomics Lead Engineer", FS, HEAD, leadership=True),
    role("powertrain-lead-engineer", "Powertrain Lead Engineer", FS, HEAD, leadership=True),
    role("aerodynamics-lead-engineer", "Aerodynamics Lead Engineer", FS, HEAD, leadership=True),
    role("electronics-lead-engineer", "Electronics Lead Engineer", FS, HEAD, leadership=True),

    # --- Formula Student technical departments: members ---
    role("suspension-steering-engineer", "Suspension & Steering Engineer", FS, MEMBER),
    role("chassis-ergonomics-engineer", "Chassis & Ergonomics Engineer", FS, MEMBER),
    role("powertrain-engineer", "Powertrain Engineer", FS, MEMBER),
    role("aerodynamics-engineer", "Aerodynamics Engineer", FS, MEMBER),
    role("electronics-engineer", "Electronics Engineer", FS, MEMBER),
    role("fs-member", "Member", FS, MEMBER),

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
