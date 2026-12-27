from datetime import datetime
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from apps.members.models import Membership, OrgUnit
from apps.projects.models import Project, ProjectHierarchyRole, ProjectStatus, ProjectType
from apps.task_management.models import ProjectDepartment, Season, WorkOrder

ALGIERS = ZoneInfo("Africa/Algiers")

# Legacy dev-only demo keys migrated to DEV27/DIC27/DJPO so canonical keys never collide.
LEGACY_DEMO_KEYS = {
    "demo-ev-2027": ("EV27", "DEV27"),
    "demo-ic-2027": ("IC27", "DIC27"),
    "demo-open-day": ("JPO", "DJPO"),
}

PROJECTS = [
    {
        "code": "fs-2027",
        "key": "FS27",
        "name": "Formula Student 2026-2027",
        "project_type": ProjectType.TECHNICAL,
        "hierarchy_role": ProjectHierarchyRole.PROGRAM,
        "parent_code": None,
        "org_unit_code": "fs-team",
        "status": ProjectStatus.ACTIVE,
        "pm_role_codes": ("team-lead", "project-manager"),
        "description": (
            "Main Formula Student technical program container grouping the IC and EV "
            "vehicle parts under the shared Formula Student Team organization."
        ),
        "participating_dept_codes": [],
    },
    {
        "code": "ic-2027",
        "key": "IC27",
        "name": "Formula Student IC 2027",
        "project_type": ProjectType.TECHNICAL,
        "hierarchy_role": ProjectHierarchyRole.PART,
        "parent_code": "fs-2027",
        "org_unit_code": "fs-team",
        "status": ProjectStatus.ACTIVE,
        "pm_role_codes": ("team-lead", "project-manager"),
        "description": "Formula Student Internal Combustion (IC) vehicle project.",
        "participating_dept_codes": [
            "fs-team-board",
            "fs-suspension-steering",
            "fs-chassis-ergonomics",
            "fs-powertrain",
            "fs-aerodynamics",
            "fs-electronics",
        ],
    },
    {
        "code": "ev-2027",
        "key": "EV27",
        "name": "Formula Student EV 2027",
        "project_type": ProjectType.TECHNICAL,
        "hierarchy_role": ProjectHierarchyRole.PART,
        "parent_code": "fs-2027",
        "org_unit_code": "fs-team",
        "status": ProjectStatus.ACTIVE,
        "pm_role_codes": ("team-lead", "project-manager"),
        "description": "Formula Student Electric Vehicle (EV) project.",
        "participating_dept_codes": [
            "fs-team-board",
            "fs-electronics",
        ],
    },
    {
        "code": "rov-2027",
        "key": "ROV27",
        "name": "MATE ROV Pioneer 2027",
        "project_type": ProjectType.TECHNICAL,
        "hierarchy_role": ProjectHierarchyRole.PROGRAM,
        "parent_code": None,
        "org_unit_code": "rov-team",
        "status": ProjectStatus.ACTIVE,
        "pm_role_codes": ("project-manager", "team-lead"),
        "description": "MATE ROV Pioneer 2027 underwater robotics competition project (48 V / 30 A).",
        "participating_dept_codes": [],
        "optional_org_unit": True,
    },
]


def _resolve_project_manager(org_unit: OrgUnit, preferred_role_codes: tuple[str, ...]):
    """
    Dynamically resolve the Project Manager from active leadership memberships
    rather than hardcoding any specific member identity.
    """
    for role_code in preferred_role_codes:
        m = (
            Membership.objects.filter(
                Q(org_unit=org_unit) | Q(org_unit__parent=org_unit),
                role__code=role_code,
                end_date__isnull=True,
            )
            .select_related("member")
            .order_by("id")
            .first()
        )
        if m is not None:
            return m.member

    for role_code in preferred_role_codes:
        m = (
            Membership.objects.filter(
                role__code=role_code,
                end_date__isnull=True,
            )
            .select_related("member")
            .order_by("id")
            .first()
        )
        if m is not None:
            return m.member

    m = (
        Membership.objects.filter(
            role__can_be_project_manager=True,
            end_date__isnull=True,
        )
        .select_related("member")
        .order_by("id")
        .first()
    )
    return m.member if m is not None else None


class Command(BaseCommand):
    help = (
        "Idempotently seed Formula Student parent program (fs-2027), IC & EV child parts, "
        "MATE ROV technical program (rov-2027), and default active season."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        # Free canonical keys if legacy dev demo rows still hold them.
        for demo_code, (old_key, new_key) in LEGACY_DEMO_KEYS.items():
            if not Project.objects.filter(key=new_key).exists():
                Project.objects.filter(code=demo_code, key=old_key).update(key=new_key)

        season = Season.objects.filter(is_active=True).first()
        if season is None:
            season, created = Season.objects.get_or_create(
                code="s2026-2027",
                defaults={
                    "year": 2027,
                    "label": "2026-2027",
                    "is_active": True,
                    "scoring_cutoff_at": datetime(2027, 7, 31, 23, 59, tzinfo=ALGIERS),
                },
            )
            if not created and not season.is_active:
                season.is_active = True
                season.save(update_fields=["is_active", "updated_at"])
            self.stdout.write(f"  {'created' if created else 'activated'} season: {season.label}")

        units = {u.code: u for u in OrgUnit.objects.filter(code__isnull=False)}
        seeded_by_code: dict[str, Project] = {}

        for spec in PROJECTS:
            org_unit = units.get(spec["org_unit_code"])
            if org_unit is None:
                if spec.get("optional_org_unit"):
                    continue
                raise CommandError(
                    f"OrgUnit '{spec['org_unit_code']}' not found. Run seed_org_units first."
                )

            parent_project = None
            if spec["parent_code"]:
                parent_project = seeded_by_code.get(spec["parent_code"]) or Project.objects.filter(
                    code=spec["parent_code"]
                ).first()
                if parent_project is None:
                    raise CommandError(
                        f"Parent project '{spec['parent_code']}' must be seeded before '{spec['code']}'."
                    )

            pm = _resolve_project_manager(org_unit, spec["pm_role_codes"])
            desired_key = spec.get("key", "")
            if desired_key and Project.objects.filter(key=desired_key).exclude(code=spec["code"]).exists():
                desired_key = ""

            proj, created = Project.objects.get_or_create(
                code=spec["code"],
                defaults={
                    "key": desired_key,
                    "name": spec["name"],
                    "project_type": spec["project_type"],
                    "hierarchy_role": spec["hierarchy_role"],
                    "parent_project": parent_project,
                    "org_unit": org_unit,
                    "status": spec["status"],
                    "project_manager": pm,
                    "season": season,
                    "description": spec["description"],
                },
            )
            if created:
                self.stdout.write(f"  created project: {proj.name} ({proj.code})")
            else:
                changed = []
                for field, value in (
                    ("name", spec["name"]),
                    ("project_type", spec["project_type"]),
                    ("hierarchy_role", spec["hierarchy_role"]),
                    ("parent_project", parent_project),
                    ("org_unit", org_unit),
                    ("description", spec["description"]),
                ):
                    if getattr(proj, field) != value:
                        setattr(proj, field, value)
                        changed.append(field)
                if not proj.key and desired_key:
                    proj.key = desired_key
                    changed.append("key")
                if proj.project_manager_id is None and pm is not None:
                    proj.project_manager = pm
                    changed.append("project_manager")
                if proj.season_id is None:
                    proj.season = season
                    changed.append("season")
                if changed:
                    proj.save(update_fields=changed + ["updated_at"])
                    self.stdout.write(f"  updated project: {proj.code} ({', '.join(changed)})")

            seeded_by_code[spec["code"]] = proj

            if proj.project_manager_id is not None:
                from apps.projects.services import ProjectMemberService

                ProjectMemberService.sync_pm_row_for_project(proj)

            desired_dept_ids = []
            for dept_code in spec["participating_dept_codes"]:
                dept = units.get(dept_code)
                if dept is None:
                    raise CommandError(
                        f"OrgUnit '{dept_code}' not found. Run seed_org_units first."
                    )
                ProjectDepartment.objects.get_or_create(project=proj, org_unit=dept)
                desired_dept_ids.append(dept.id)

            # Prune stale seeded department links that have no WorkOrders on this project
            stale_pds = ProjectDepartment.objects.filter(
                project=proj, org_unit__is_system_seeded=True
            ).exclude(org_unit_id__in=desired_dept_ids)
            for stale_pd in stale_pds:
                if not WorkOrder.objects.filter(
                    project=proj, department_id=stale_pd.org_unit_id
                ).exists():
                    stale_pd.delete()
                    self.stdout.write(
                        f"  removed stale project_department: ({proj.code}, {stale_pd.org_unit.code})"
                    )

            # Keep legacy Project.departments M2M synchronized with ProjectDepartment rows
            all_pd_ids = list(
                ProjectDepartment.objects.filter(project=proj).values_list("org_unit_id", flat=True)
            )
            proj.departments.set(all_pd_ids)

        canonical_count = Project.objects.filter(code__in=[s["code"] for s in PROJECTS]).count()
        self.stdout.write(
            self.style.SUCCESS(f"Done. {canonical_count} canonical seeded projects.")
        )
