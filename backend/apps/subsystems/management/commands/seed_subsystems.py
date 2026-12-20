from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.members.models import TECHNICAL_DEPT_TYPES, Member, Membership, OrgUnit
from apps.projects.models import Project
from apps.subsystems.models import (
    LifecycleStep,
    MemberLevel,
    MemberSubsystem,
    Subsystem,
    SubsystemStatus,
    SubsystemStatusHistory,
    SubsystemStatusSource,
    SubsystemStepProgress,
)

MAIN = MemberLevel.MAIN
JUNIOR = MemberLevel.JUNIOR

# (code, name, project_code, org_unit_code, parent_code, initial_status, description)
# Parents MUST appear before their children.
SUBSYSTEMS = [
    # ================ IC Project (ic-2027) — 15 subsystems ================
    # Suspension & Steering
    ("ic-steering-system", "Steering System", "ic-2027", "fs-suspension-steering", None, SubsystemStatus.ACTIVE, ""),
    ("ic-suspension-design", "Suspension Design", "ic-2027", "fs-suspension-steering", None, SubsystemStatus.ACTIVE, ""),
    ("ic-vehicle-dynamics", "Vehicle Dynamics", "ic-2027", "fs-suspension-steering", None, SubsystemStatus.ACTIVE, ""),
    # Chassis & Ergonomics
    ("ic-chassis-design", "Chassis Design", "ic-2027", "fs-chassis-ergonomics", None, SubsystemStatus.ACTIVE, ""),
    ("ic-ergonomics", "Ergonomics", "ic-2027", "fs-chassis-ergonomics", None, SubsystemStatus.ACTIVE, ""),
    # Powertrain (IC)
    ("ic-intake-exhaust", "Intake / Exhaust", "ic-2027", "fs-powertrain", None, SubsystemStatus.ACTIVE, ""),
    ("ic-drivetrain", "Drivetrain", "ic-2027", "fs-powertrain", None, SubsystemStatus.ACTIVE, ""),
    ("ic-braking-system", "Braking System", "ic-2027", "fs-powertrain", None, SubsystemStatus.ACTIVE, ""),
    ("ic-cooling-fuel-system", "Cooling / Fuel System", "ic-2027", "fs-powertrain", None, SubsystemStatus.ACTIVE, ""),
    # Aerodynamics
    ("ic-aerodynamics-cfd", "Aerodynamics & CFD", "ic-2027", "fs-aerodynamics", None, SubsystemStatus.ACTIVE, ""),
    ("ic-chassis-aero", "Chassis & Aero", "ic-2027", "fs-aerodynamics", None, SubsystemStatus.ACTIVE, ""),
    # Electronics — Phase 2 IC Car (planned, TBD)
    (
        "ic-elec-wiring-harness",
        "Wiring Harness",
        "ic-2027",
        "fs-electronics",
        None,
        SubsystemStatus.PLANNED,
        "Shutdown circuit, main harness, connectors",
    ),
    (
        "ic-elec-safety-control",
        "Safety & Control Systems Design",
        "ic-2027",
        "fs-electronics",
        None,
        SubsystemStatus.PLANNED,
        "BSPD, APPS",
    ),
    (
        "ic-elec-sensors-actuators",
        "Sensors & Actuators",
        "ic-2027",
        "fs-electronics",
        None,
        SubsystemStatus.PLANNED,
        "Actuator design, data acquisition",
    ),
    (
        "ic-elec-embedded-systems",
        "Embedded Systems",
        "ic-2027",
        "fs-electronics",
        None,
        SubsystemStatus.PLANNED,
        "Embedded systems, ECU, dashboard",
    ),
    # ================ EV Project (ev-2027) — 9 subsystems ================
    # Powertrain (EV)
    ("ev-powertrain", "EV Powertrain", "ev-2027", "fs-powertrain", None, SubsystemStatus.ACTIVE, ""),
    # Electronics — Phase 1 EV Car (hierarchical HV & LV systems)
    ("ev-hv-system", "HV System", "ev-2027", "fs-electronics", None, SubsystemStatus.ACTIVE, "High-voltage architecture"),
    ("ev-hv-battery-bms", "HV Battery & Battery Management", "ev-2027", "fs-electronics", "ev-hv-system", SubsystemStatus.ACTIVE, ""),
    ("ev-hv-motors-data", "HV Motors & Motor Data", "ev-2027", "fs-electronics", "ev-hv-system", SubsystemStatus.ACTIVE, ""),
    ("ev-hv-wiring-harness", "HV Wiring Harness", "ev-2027", "fs-electronics", "ev-hv-system", SubsystemStatus.ACTIVE, ""),
    ("ev-lv-system", "LV System", "ev-2027", "fs-electronics", None, SubsystemStatus.ACTIVE, "Low-voltage architecture"),
    (
        "ev-lv-wiring-comm",
        "LV Wiring Harness & Inter-System Communication",
        "ev-2027",
        "fs-electronics",
        "ev-lv-system",
        SubsystemStatus.ACTIVE,
        "",
    ),
    ("ev-lv-control-safety", "Control & Safety Systems", "ev-2027", "fs-electronics", "ev-lv-system", SubsystemStatus.ACTIVE, ""),
    ("ev-lv-sensors-daq", "Sensors & Data Acquisition", "ev-2027", "fs-electronics", "ev-lv-system", SubsystemStatus.ACTIVE, ""),
]

# (subsystem_code, member_code, member_level)
ASSIGNMENTS = [
    # Suspension & Steering (IC)
    ("ic-steering-system", "abdelmadjid-ouldali", MAIN),
    ("ic-suspension-design", "arfi-maya", MAIN),
    ("ic-vehicle-dynamics", "hadji-akram-rami", MAIN),
    # Chassis & Ergonomics (IC)
    ("ic-chassis-design", "abbas-mohamed-issam", MAIN),
    ("ic-ergonomics", "hadjout-yacine", MAIN),
    # Powertrain (IC + EV)
    ("ic-intake-exhaust", "dekali-yacine", MAIN),
    ("ic-drivetrain", "khaouni-youcef-nadjib", MAIN),
    ("ic-braking-system", "mouassa-sara-cerine", MAIN),
    ("ic-cooling-fuel-system", "didani-ismail", MAIN),
    ("ev-powertrain", "benchohrani-mohammed-rayane", MAIN),
    # Aerodynamics (IC)
    ("ic-aerodynamics-cfd", "abderrahmene-khelifi", MAIN),
    ("ic-chassis-aero", "bekhouche-manel", MAIN),
    # Electronics — Phase 1 EV Car
    ("ev-hv-battery-bms", "yanir-iskandar-louni", MAIN),
    ("ev-hv-battery-bms", "bechim-abderraouf", MAIN),
    ("ev-hv-motors-data", "abdessad-deghnouche", MAIN),
    ("ev-hv-motors-data", "yanir-iskandar-louni", MAIN),
    ("ev-hv-motors-data", "amrouche-mohamed-islam", JUNIOR),
    ("ev-hv-wiring-harness", "amara-sarah-lyna", MAIN),
    ("ev-hv-wiring-harness", "chikhar-hani-sofiane", MAIN),  # Confirmed: main on HV Wiring Harness
    ("ev-lv-wiring-comm", "lamis-hachemi", MAIN),
    ("ev-lv-wiring-comm", "rayane-chouache", MAIN),
    ("ev-lv-control-safety", "abdessad-deghnouche", MAIN),
    ("ev-lv-control-safety", "yanir-iskandar-louni", MAIN),
    ("ev-lv-control-safety", "mohamed-amine-bennouar", MAIN),
    ("ev-lv-control-safety", "bennadir-saber-ayoub", JUNIOR),
    ("ev-lv-control-safety", "azzam-amir", JUNIOR),
    ("ev-lv-sensors-daq", "bouabdallah-abdelhalim", MAIN),
    ("ev-lv-sensors-daq", "walid-mahmoudi", MAIN),
    ("ev-lv-sensors-daq", "amrouche-mohamed-islam", JUNIOR),
    ("ev-lv-sensors-daq", "bennadir-saber-ayoub", JUNIOR),
]

# Seeded per-project initial step selections applied to each subsystem in that project:
#   - ic-2027 subsystems use all 7 default lifecycle steps (1..7)
#   - ev-2027 subsystems use default steps 1..4
SEEDED_SUBSYSTEM_STEP_ORDERS = {
    "ic-2027": (1, 2, 3, 4, 5, 6, 7),
    "ev-2027": (1, 2, 3, 4),
}


class Command(BaseCommand):
    help = "Idempotently seed canonical Formula Student subsystems, lifecycles, and engineer assignments."

    @transaction.atomic
    def handle(self, *args, **options):
        projects = {p.code: p for p in Project.objects.filter(code__isnull=False)}
        units = {u.code: u for u in OrgUnit.objects.filter(code__isnull=False)}
        members = {m.code: m for m in Member.objects.filter(code__isnull=False)}
        default_steps_by_order = {
            s.step_order: s
            for s in LifecycleStep.objects.filter(project__isnull=True).order_by("step_order", "id")
        }

        for req_proj in ("ic-2027", "ev-2027"):
            if req_proj not in projects:
                raise CommandError(f"Project '{req_proj}' not found. Run seed_projects first.")
        if len(default_steps_by_order) < 7:
            raise CommandError("Default 7 LifecycleStep rows not found. Run seed_lifecycle_steps first.")

        subsystems_by_code: dict[str, Subsystem] = {}
        created_subs = 0

        for code, name, proj_code, unit_code, parent_code, init_status, desc in SUBSYSTEMS:
            project = projects[proj_code]
            org_unit = units.get(unit_code)
            if org_unit is None or org_unit.type not in TECHNICAL_DEPT_TYPES:
                raise CommandError(
                    f"Technical department OrgUnit '{unit_code}' not found. Run seed_org_units first."
                )
            parent = subsystems_by_code.get(parent_code) if parent_code else None
            if parent_code and parent is None:
                raise CommandError(f"Parent subsystem '{parent_code}' must be seeded before '{code}'.")

            sub, created = Subsystem.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "description": desc,
                    "project": project,
                    "org_unit": org_unit,
                    "parent_subsystem": parent,
                    "status": init_status,
                },
            )
            if created:
                created_subs += 1
                self.stdout.write(f"  created subsystem: [{proj_code}] {name}")
            else:
                # Never overwrite live operational status on re-run
                changed = []
                for field, val in (
                    ("name", name),
                    ("description", desc),
                    ("project", project),
                    ("org_unit", org_unit),
                    ("parent_subsystem", parent),
                ):
                    if getattr(sub, field) != val:
                        setattr(sub, field, val)
                        changed.append(field)
                if changed:
                    sub.save(update_fields=changed + ["updated_at"])
                    self.stdout.write(f"  updated subsystem: {code} ({', '.join(changed)})")

            subsystems_by_code[code] = sub

            # Ensure initial status history exists (idempotent)
            if not SubsystemStatusHistory.objects.filter(subsystem=sub).exists():
                SubsystemStatusHistory.objects.create(
                    subsystem=sub,
                    from_status="",
                    to_status=sub.status,
                    source=SubsystemStatusSource.SEED,
                    reason="Seeded initial subsystem status",
                )

            # Ensure this subsystem's configured lifecycle steps exist (idempotent; preserves progress)
            desired_orders = SEEDED_SUBSYSTEM_STEP_ORDERS.get(proj_code, tuple(default_steps_by_order.keys()))
            desired_steps = [default_steps_by_order[o] for o in desired_orders if o in default_steps_by_order]
            desired_ids = {step.id for step in desired_steps}

            # Prune untouched placeholder rows outside desired set before setting orders
            SubsystemStepProgress.objects.filter(
                subsystem=sub,
                is_complete=False,
                notes="",
            ).exclude(lifecycle_step_id__in=desired_ids).delete()

            existing_by_step = {
                r.lifecycle_step_id: r
                for r in SubsystemStepProgress.objects.filter(subsystem=sub)
            }
            for idx, step in enumerate(desired_steps, start=1):
                row = existing_by_step.get(step.id)
                if row is None:
                    SubsystemStepProgress.objects.create(
                        subsystem=sub,
                        lifecycle_step=step,
                        step_order=idx,
                    )
                elif row.step_order != idx:
                    row.step_order = idx
                    row.save(update_fields=["step_order", "updated_at"])

        created_assigns = 0
        for sub_code, member_code, level in ASSIGNMENTS:
            sub = subsystems_by_code.get(sub_code)
            member = members.get(member_code)
            if sub is None:
                raise CommandError(f"Unknown subsystem code '{sub_code}' in ASSIGNMENTS.")
            if member is None:
                raise CommandError(
                    f"Member '{member_code}' not found. Run seed_members first."
                )

            active_ms = MemberSubsystem.objects.filter(
                subsystem=sub, member=member, end_date__isnull=True
            ).first()
            if active_ms is None:
                # Only seed if no assignment row exists at all for (sub, member)
                if not MemberSubsystem.objects.filter(subsystem=sub, member=member).exists():
                    MemberSubsystem.objects.create(
                        subsystem=sub,
                        member=member,
                        member_level=level,
                    )
                    created_assigns += 1
            elif active_ms.member_level != level:
                active_ms.member_level = level
                active_ms.save(update_fields=["member_level"])

            # Populate home subsystem on active department Membership if unset
            dept_membership = Membership.objects.filter(
                member=member,
                org_unit=sub.org_unit,
                end_date__isnull=True,
                subsystem__isnull=True,
            ).first()
            if dept_membership is not None:
                dept_membership.subsystem = sub
                dept_membership.save(update_fields=["subsystem"])

        canonical_subs = Subsystem.objects.filter(code__isnull=False).exclude(code__startswith="demo-").count()
        active_assigns = MemberSubsystem.objects.filter(
            end_date__isnull=True, subsystem__code__isnull=False
        ).exclude(subsystem__code__startswith="demo-").count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Done. {canonical_subs} seeded subsystems ({created_subs} newly created), "
                f"{active_assigns} active assignments ({created_assigns} newly created)."
            )
        )
