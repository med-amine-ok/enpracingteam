"""Seeds the work/scoring module: FormulaVersion v1.0, active Season s2026-2027 (with Algiers cutoff),
the 3 isolated non-leadership ranking roles, and the 3 ranking Django Groups. Safe to re-run."""

from datetime import datetime, time
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.members.models import MemberRoleType, Role, RoleScope, RoleScopeLevel
from apps.members.services import GROUP_PERMISSIONS, RANKING_CODE_TO_GROUP
from apps.task_management.models import FormulaVersion, Season


class Command(BaseCommand):
    help = "Seed scoring formula v1.0, active season, ranking roles, and ranking groups (safe to re-run)."

    @transaction.atomic
    def handle(self, *args, **options):
        self._seed_formula_version()
        self._seed_active_season()
        self._seed_ranking_roles_and_groups()
        self.stdout.write(self.style.SUCCESS("Work module seeded."))

    def _seed_formula_version(self):
        formula, created = FormulaVersion.objects.get_or_create(
            code="v1.0",
            defaults={"description": "ENP Racing Season 1 Scoring Formula (v1.0)."},
        )
        if not FormulaVersion.objects.filter(is_current=True).exists():
            formula.is_current = True
            formula.save(update_fields=["is_current"])
        self.stdout.write(f"  {'created' if created else 'ok'}: formula {formula.code}")

    def _seed_active_season(self):
        if not Season.objects.filter(is_active=True).exists():
            cutoff = datetime.combine(
                datetime(2027, 7, 31).date(),
                time(23, 59),
                tzinfo=ZoneInfo("Africa/Algiers"),
            )
            season, created = Season.objects.get_or_create(
                code="s2026-2027",
                defaults={
                    "year": 2027,
                    "label": "2026-2027",
                    "scoring_cutoff_at": cutoff,
                    "is_active": True,
                },
            )
            if not season.is_active:
                season.is_active = True
                season.save(update_fields=["is_active"])
            self.stdout.write(f"  {'created' if created else 'ok'}: current season {season.label}")

    def _seed_ranking_roles_and_groups(self):
        groups = {}
        for name in ("Ranking Admins", "Ranking Config Admins", "Ranking Publish Admins"):
            group, created = Group.objects.get_or_create(name=name)
            codenames = [c.split(".", 1)[1] for c in GROUP_PERMISSIONS[name]]
            perms = Permission.objects.filter(
                content_type__app_label="task_management",
                codename__in=codenames,
            )
            if perms.exists():
                group.permissions.set(perms)
            groups[name] = group
            self.stdout.write(f"  {'created' if created else 'ok'}: group '{name}' ({perms.count()} perms)")

        ranking_roles = (
            ("ranking-admin", "Ranking Administrator"),
            ("ranking-config-admin", "Ranking Configuration Administrator"),
            ("ranking-publish-admin", "Ranking Publication Administrator"),
        )
        for code, name in ranking_roles:
            group = groups[RANKING_CODE_TO_GROUP[code]]
            _, created = Role.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "role_type": MemberRoleType.MEMBER,
                    "scope": RoleScope.CLUB,
                    "permission_group": group,
                    "default_scope_level": RoleScopeLevel.GLOBAL,
                    "is_leadership": False,
                    "grants_executive_bureau": False,
                    "can_be_project_manager": False,
                    "is_system_seeded": True,
                },
            )
            self.stdout.write(f"  {'created' if created else 'ok'}: role '{code}'")
