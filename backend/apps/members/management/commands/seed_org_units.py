from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import ProtectedError

from apps.members.models import OrgUnit, OrgUnitType

ROOT = OrgUnitType.ROOT
GOV = OrgUnitType.GOVERNING_BODY
DEPT = OrgUnitType.CLUB_DEPARTMENT
TECH_TEAM = OrgUnitType.TECHNICAL_TEAM
TECH_DEPT = OrgUnitType.TECHNICAL_DEPARTMENT


def unit(code, name, type_, parent=None, aliases=(), legacy_codes=(), is_team_board=False):
    """
    code         : stable identity. NEVER change it once it is in use.
    name         : display name. Change it freely.
    parent       : code of the parent unit (it must appear EARLIER in the list).
    aliases      : old names, used once to adopt existing rows that have no code yet.
    legacy_codes : old codes migrated in-place (e.g. 'mate-rov' -> 'rov-team').
    """
    return {
        "code": code,
        "name": name,
        "type": type_,
        "parent": parent,
        "is_team_board": is_team_board,
        "aliases": list(aliases),
        "legacy_codes": list(legacy_codes),
    }


# ------------------------------------------------------------------
# THE CANONICAL STRUCTURE (Project B / ENPRacingTeam101 source of truth).
# Edit this list, then run: python manage.py seed_org_units
# ------------------------------------------------------------------
UNITS = [
    unit("enp-racing-team", "ENP Racing Team", ROOT),

    unit("board", "Board of Directors", GOV, "enp-racing-team",
         aliases=["Conseil d'Administration"]),
    unit("executive-bureau", "Executive Bureau", GOV, "enp-racing-team",
         aliases=["Bureau Exécutif"]),

    unit("dept-projet", "Project Department", DEPT, "enp-racing-team",
         aliases=["Département Projet"]),
    unit("dept-training-industry", "Training & Industry Department", DEPT, "enp-racing-team",
         aliases=["Département Formation & Industrie"]),
    unit("dept-media", "Media & Scientific Journalism Department", DEPT, "enp-racing-team",
         aliases=["Département Médias & Journalisme Scientifique"]),
    unit("dept-information-systems", "Information Systems Department", DEPT, "enp-racing-team",
         aliases=["Département Systèmes d'Information"]),
    unit("dept-business-projects", "Business & Innovation Department", DEPT, "enp-racing-team",
         aliases=["Département Business Projects", "Département Business & Innovation", "Business Projects Department"]),
    unit("dept-operations", "Operations & Partnerships Department", DEPT, "enp-racing-team",
         aliases=["Département Opérations & Partenariats"]),

    unit("fs-team", "Formula Student Team", TECH_TEAM, "dept-projet"),
    unit("fs-team-board", "Team Board", TECH_DEPT, "fs-team", is_team_board=True),
    unit("fs-suspension-steering", "Suspension & Steering", TECH_DEPT, "fs-team"),
    unit("fs-chassis-ergonomics", "Chassis & Ergonomics", TECH_DEPT, "fs-team"),
    unit("fs-powertrain", "Powertrain", TECH_DEPT, "fs-team"),
    unit("fs-aerodynamics", "Aerodynamics", TECH_DEPT, "fs-team"),
    unit("fs-electronics", "Electronics", TECH_DEPT, "fs-team"),

    unit("rov-team", "MATE ROV Team", TECH_TEAM, "dept-projet",
         aliases=["MATE ROV"], legacy_codes=["mate-rov"]),
]


class Command(BaseCommand):
    help = "Sync the organizational structure with the canonical UNITS list (safe to re-run)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--prune",
            action="store_true",
            help="Explicitly prune obsolete system-seeded org units not listed in UNITS.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        self._validate()

        by_code = {}
        for spec in UNITS:
            parent = by_code[spec["parent"]] if spec["parent"] else None
            by_code[spec["code"]] = self._sync(spec, parent)

        self._prune(set(by_code), force_prune=bool(options.get("prune")))

        unmanaged = OrgUnit.objects.filter(code__isnull=True)
        if unmanaged.exists():
            names = ", ".join(u.name for u in unmanaged)
            self.stdout.write(self.style.WARNING(f"  not managed by the seed (no code): {names}"))

        self.stdout.write(self.style.SUCCESS(
            f"Done. {OrgUnit.objects.filter(is_active=True).count()} active org units."
        ))
        self.stdout.write("")
        self._print_tree(by_code[UNITS[0]["code"]], 0)

    def _validate(self):
        seen = set()
        for spec in UNITS:
            if spec["code"] in seen:
                raise CommandError(f"Duplicate code: {spec['code']}")
            if spec["parent"] and spec["parent"] not in seen:
                raise CommandError(
                    f"'{spec['code']}': parent '{spec['parent']}' must be defined earlier in the list."
                )
            seen.add(spec["code"])

    def _sync(self, spec, parent):
        obj = OrgUnit.objects.filter(code=spec["code"]).first()

        if obj is None and spec["legacy_codes"]:
            obj = OrgUnit.objects.filter(code__in=spec["legacy_codes"]).order_by("id").first()

        if obj is None:
            names = [spec["name"], *spec["aliases"]]
            obj = OrgUnit.objects.filter(code__isnull=True, name__in=names).order_by("id").first()

        if obj is None:
            OrgUnit.objects.create(
                code=spec["code"],
                name=spec["name"],
                type=spec["type"],
                parent=parent,
                is_team_board=spec["is_team_board"],
                is_system_seeded=True,
            )
            self.stdout.write(f"  created: {spec['name']}")
            return OrgUnit.objects.get(code=spec["code"])

        desired = {
            "code": spec["code"],
            "name": spec["name"],
            "type": spec["type"],
            "parent_id": parent.id if parent else None,
            "is_team_board": spec["is_team_board"],
            "is_active": True,
            "is_system_seeded": True,
        }
        changed = [f for f, v in desired.items() if getattr(obj, f) != v]
        if changed:
            for f in changed:
                setattr(obj, f, desired[f])
            obj.save()
            self.stdout.write(f"  updated: {spec['name']} ({', '.join(changed)})")
        return obj

    def _prune(self, kept_codes, *, force_prune: bool = False):
        """
        Safely prune obsolete *system-seeded* org units removed from UNITS.
        Never deletes or deactivates admin-created org units (is_system_seeded=False).
        """
        obsolete = list(
            OrgUnit.objects.filter(is_system_seeded=True, code__isnull=False)
            .exclude(code__in=kept_codes)
        )
        if not force_prune and not obsolete:
            return

        progress = True
        while obsolete and progress:
            progress = False
            for obj in list(obsolete):
                try:
                    with transaction.atomic():
                        obj.delete()
                except ProtectedError:
                    continue
                obsolete.remove(obj)
                progress = True
                self.stdout.write(f"  removed: {obj.name}")
        for obj in obsolete:
            if obj.is_active:
                obj.is_active = False
                obj.save()
                self.stdout.write(self.style.WARNING(f"  in use, deactivated instead: {obj.name}"))

    def _print_tree(self, obj, depth):
        self.stdout.write("  " * depth + ("└─ " if depth else "") + obj.name)
        for child in obj.children.filter(is_active=True).order_by("id"):
            self._print_tree(child, depth + 1)
