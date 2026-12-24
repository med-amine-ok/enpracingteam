"""
LifecycleService — manages the 7-step default global LifecycleStep template catalog,
per-subsystem lifecycle configuration (default 7 steps, subset/reordered steps, custom
steps, and validation-gate overrides), and per-subsystem step progress toggles.

Domain model:
  - `LifecycleStep(project=None)` = reusable default template catalog (7 seeded steps).
  - `LifecycleStep(project=P)` = custom step definition scoped to project `P` (never
    pollutes the global default catalog and never leaks to other projects).
  - `SubsystemStepProgress` = authoritative ordered lifecycle + progress checklist
    owned directly by each `Subsystem` (`step_order`, `is_validation_step_override`,
    `is_complete`, `completed_at`, `validated_by`, `notes`).
"""
from __future__ import annotations

from collections import defaultdict

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F, Max, Q
from django.utils import timezone

from apps.communication import notify as comm_notify
from apps.communication.models import NotificationKind
from apps.members.models import Member
from apps.projects.models import Project
from apps.projects.permissions import is_project_manager_of
from apps.subsystems.models import (
    LifecycleStep,
    MemberSubsystem,
    Subsystem,
    SubsystemStatusSource,
    SubsystemStepProgress,
)
from apps.subsystems.permissions import (
    can_manage_subsystem_dept,
    is_assigned_to_subsystem,
    is_system_admin,
)


class LifecycleService:
    """Service layer for global default LifecycleSteps and per-subsystem lifecycles."""

    # ------------------------------------------------------------------
    # Lookup Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def default_template_steps() -> list[LifecycleStep]:
        """Return the ordered global default template steps (normally 7 seeded steps)."""
        return list(LifecycleStep.objects.filter(project__isnull=True).order_by("step_order", "id"))

    @staticmethod
    def available_steps_for_project(project: Project) -> list[LifecycleStep]:
        """Return global default template steps plus custom steps owned by `project`
        (and, for a child Part, reusable custom steps owned by its parent Program)."""
        q = Q(project__isnull=True) | Q(project_id=project.id)
        if project.parent_project_id is not None:
            q |= Q(project_id=project.parent_project_id)
        return list(
            LifecycleStep.objects.filter(q).order_by("project_id", "step_order", "id")
        )

    @staticmethod
    def applicable_steps_for_subsystem(subsystem: Subsystem) -> list[SubsystemStepProgress]:
        """Return the ordered `SubsystemStepProgress` rows defining `subsystem`'s lifecycle."""
        return list(
            SubsystemStepProgress.objects.filter(subsystem_id=subsystem.id)
            .select_related("lifecycle_step", "validated_by")
            .order_by("step_order", "id")
        )

    @staticmethod
    def applicable_steps_by_subsystems(
        subsystem_ids: list[int] | set[int],
    ) -> dict[int, list[SubsystemStepProgress]]:
        """Batch-fetch ordered `SubsystemStepProgress` rows for multiple subsystems in 1 query."""
        if not subsystem_ids:
            return {}
        by_sub: dict[int, list[SubsystemStepProgress]] = defaultdict(list)
        for row in (
            SubsystemStepProgress.objects.filter(subsystem_id__in=subsystem_ids)
            .select_related("lifecycle_step", "validated_by")
            .order_by("subsystem_id", "step_order", "id")
        ):
            by_sub[row.subsystem_id].append(row)
        return dict(by_sub)

    @staticmethod
    def step_applies_to_subsystem(step: LifecycleStep, subsystem: Subsystem) -> bool:
        """Return True iff `step` is part of `subsystem`'s configured lifecycle."""
        allowed_project_ids = {subsystem.project_id}
        if subsystem.project.parent_project_id is not None:
            allowed_project_ids.add(subsystem.project.parent_project_id)
        if step.project_id is not None and step.project_id not in allowed_project_ids:
            return False
        return SubsystemStepProgress.objects.filter(
            subsystem_id=subsystem.id,
            lifecycle_step_id=step.id,
        ).exists()

    @staticmethod
    def step_applies_to_project(step: LifecycleStep, project: Project) -> bool:
        """
        Project-level applicability helper for Deliverables that have `subsystem=None`:
          - Custom steps belonging to another unrelated project are strictly rejected
            (a child Part may reuse custom steps owned by its parent Program).
          - If `project` has configured subsystem lifecycles, `step` must appear on at least
            one subsystem of `project`.
          - If `project` has no subsystems yet, any global default or allowed custom step applies.
        """
        allowed_project_ids = {project.id}
        if project.parent_project_id is not None:
            allowed_project_ids.add(project.parent_project_id)
        if step.project_id is not None and step.project_id not in allowed_project_ids:
            return False
        if SubsystemStepProgress.objects.filter(subsystem__project_id=project.id).exists():
            return SubsystemStepProgress.objects.filter(
                subsystem__project_id=project.id,
                lifecycle_step_id=step.id,
            ).exists()
        return True

    @staticmethod
    def can_configure_subsystem_lifecycle(actor: Member, subsystem: Subsystem) -> bool:
        """
        Subsystems' lifecycles can be configured by:
          - Club System Admin
          - Technical Team Admin or active Technical Dept Head of `subsystem.org_unit`
          - Designated Project Manager of `subsystem.project`
        """
        return (
            is_system_admin(actor)
            or can_manage_subsystem_dept(actor, subsystem.org_unit_id)
            or is_project_manager_of(actor, subsystem.project)
        )

    # ------------------------------------------------------------------
    # Custom Step Resolution & Per-Subsystem Lifecycle Configuration
    # ------------------------------------------------------------------

    @staticmethod
    def _get_or_create_project_custom_step(
        project: Project,
        *,
        name: str,
        step_order: int,
        is_validation_step: bool = False,
    ) -> LifecycleStep:
        """
        Create (or reuse by case-insensitive name within `project`) a project-private
        custom `LifecycleStep` so multiple subsystems in the same project can share
        a custom step name cleanly without polluting the global 7-step catalog.
        """
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValidationError({"name": ["Custom lifecycle step name is required."]})
        existing = LifecycleStep.objects.filter(project=project, name__iexact=cleaned).first()
        if existing is not None:
            return existing
        return LifecycleStep.objects.create(
            project=project,
            step_order=step_order,
            name=cleaned,
            is_validation_step=bool(is_validation_step),
            requires_validation=bool(is_validation_step),
            is_system_seeded=False,
        )

    @staticmethod
    @transaction.atomic
    def initialize_steps_for_subsystem(
        subsystem: Subsystem,
        *,
        lifecycle_spec: dict | list | None = None,
        actor: Member | None = None,
    ) -> list[SubsystemStepProgress]:
        """Attach initial ordered lifecycle steps directly to a newly created `subsystem`."""
        if lifecycle_spec is None:
            defaults = LifecycleService.default_template_steps()
            if not defaults:
                return []
            return SubsystemStepProgress.objects.bulk_create(
                [
                    SubsystemStepProgress(
                        subsystem=subsystem,
                        lifecycle_step=step,
                        step_order=idx,
                        is_validation_step_override=None,
                    )
                    for idx, step in enumerate(defaults, start=1)
                ]
            )

        if isinstance(lifecycle_spec, list):
            spec_dict = {"mode": "custom", "steps": lifecycle_spec}
        elif isinstance(lifecycle_spec, dict):
            spec_dict = lifecycle_spec
        else:
            raise ValidationError(
                {"lifecycle_steps": ["lifecycle_steps must be an object or list of step specs."]}
            )

        custom_defs = spec_dict.get("custom_steps") or []
        raw_steps = spec_dict.get("steps")
        if raw_steps is None:
            raw_steps = spec_dict.get("selected_steps")

        mode = (spec_dict.get("mode") or "").strip().lower()
        use_default = spec_dict.get("use_default")
        if use_default is None:
            if mode == "default":
                use_default = True
            elif mode == "custom":
                use_default = False
            else:
                use_default = raw_steps is None and not custom_defs

        if mode and mode not in ("default", "custom"):
            raise ValidationError(
                {"lifecycle_steps": [f"Invalid lifecycle mode '{mode}'. Allowed: 'default', 'custom'."]}
            )

        custom_by_tid: dict[str, LifecycleStep] = {}
        created_custom_list: list[tuple[LifecycleStep, dict]] = []
        for idx, cspec in enumerate(custom_defs, start=1):
            if not isinstance(cspec, dict):
                raise ValidationError({"lifecycle_steps": ["Each custom step must be an object."]})
            cname = (cspec.get("name") or "").strip()
            if not cname:
                raise ValidationError({"lifecycle_steps": ["Custom lifecycle step name is required."]})
            c_order = cspec.get("step_order") or idx
            if isinstance(c_order, bool) or not isinstance(c_order, int) or c_order < 1:
                raise ValidationError(
                    {"lifecycle_steps": ["Custom lifecycle step_order must be a positive integer."]}
                )
            step_obj = LifecycleService._get_or_create_project_custom_step(
                subsystem.project,
                name=cname,
                step_order=c_order,
                is_validation_step=bool(cspec.get("is_validation_step", False)),
            )
            tid = (cspec.get("temp_id") or "").strip()
            if tid:
                custom_by_tid[tid] = step_obj
            created_custom_list.append((step_obj, cspec))

        entries: list[tuple[int, int, bool | None]] = []

        if use_default and not raw_steps:
            defaults = LifecycleService.default_template_steps()
            cursor = 1
            for tmpl in defaults:
                entries.append((tmpl.id, cursor, None))
                cursor += 1
            for step_obj, cspec in created_custom_list:
                entries.append((step_obj.id, cspec.get("step_order") or cursor, None))
                cursor += 1
        elif raw_steps:
            for idx, entry in enumerate(raw_steps, start=1):
                if not isinstance(entry, dict):
                    raise ValidationError({"lifecycle_steps": ["Each step entry must be an object."]})
                order = entry.get("step_order", idx)
                if isinstance(order, bool) or not isinstance(order, int) or order < 1:
                    raise ValidationError(
                        {"lifecycle_steps": ["Each step_order must be a positive integer."]}
                    )
                override = entry.get("is_validation_step_override", None)
                if override is not None:
                    override = bool(override)

                if entry.get("lifecycle_step_id") is not None:
                    sid = entry["lifecycle_step_id"]
                    if isinstance(sid, bool) or not isinstance(sid, int):
                        raise ValidationError(
                            {"lifecycle_steps": ["lifecycle_step_id must be an integer."]}
                        )
                    entries.append((sid, order, override))
                elif entry.get("temp_id"):
                    tid = str(entry["temp_id"]).strip()
                    if tid not in custom_by_tid:
                        raise ValidationError(
                            {
                                "lifecycle_steps": [
                                    f"Referenced custom step temp_id '{tid}' is not defined in custom_steps."
                                ]
                            }
                        )
                    entries.append((custom_by_tid[tid].id, order, override))
                elif entry.get("name"):
                    step_obj = LifecycleService._get_or_create_project_custom_step(
                        subsystem.project,
                        name=entry["name"],
                        step_order=order,
                        is_validation_step=bool(entry.get("is_validation_step", False)),
                    )
                    entries.append((step_obj.id, order, override))
                else:
                    raise ValidationError(
                        {
                            "lifecycle_steps": [
                                "Each step must specify 'lifecycle_step_id', 'temp_id', or inline 'name'."
                            ]
                        }
                    )
        elif created_custom_list:
            for idx, (step_obj, cspec) in enumerate(created_custom_list, start=1):
                entries.append((step_obj.id, cspec.get("step_order") or idx, None))

        if not entries:
            raise ValidationError(
                {"lifecycle_steps": ["At least one lifecycle step must be configured for the subsystem."]}
            )

        return LifecycleService._apply_normalized_steps_to_subsystem(subsystem, entries, actor=actor)

    @staticmethod
    def _validate_step_entries_for_subsystem(
        subsystem: Subsystem,
        entries: list[tuple[int, int, bool | None]],
    ) -> list[tuple[int, int, bool | None]]:
        if not entries:
            raise ValidationError(
                {"steps": ["At least one lifecycle step must be configured for a subsystem."]}
            )
        seen_ids: set[int] = set()
        seen_orders: set[int] = set()
        for sid, order, _ in entries:
            if sid in seen_ids:
                raise ValidationError(
                    {"steps": [f"Duplicate lifecycle_step_id {sid} in subsystem lifecycle."]}
                )
            seen_ids.add(sid)
            if isinstance(order, bool) or not isinstance(order, int) or order < 1:
                raise ValidationError({"steps": ["Each step_order must be a positive integer."]})
            if order in seen_orders:
                raise ValidationError(
                    {"steps": [f"Duplicate step_order {order} in subsystem lifecycle."]}
                )
            seen_orders.add(order)

        step_objs = {s.id: s for s in LifecycleStep.objects.filter(id__in=seen_ids)}
        missing = sorted(seen_ids - set(step_objs.keys()))
        if missing:
            raise ValidationError(
                {"steps": [f"LifecycleStep ID(s) not found: {', '.join(map(str, missing))}."]}
            )

        allowed_project_ids = {subsystem.project_id}
        if subsystem.project.parent_project_id is not None:
            allowed_project_ids.add(subsystem.project.parent_project_id)

        for sid in seen_ids:
            step = step_objs[sid]
            if step.project_id is not None and step.project_id not in allowed_project_ids:
                raise ValidationError(
                    {
                        "steps": [
                            f"LifecycleStep '{step.name}' (id={step.id}) belongs to another project "
                            "and cannot be attached to this subsystem."
                        ]
                    }
                )

        return sorted(entries, key=lambda t: t[1])

    @staticmethod
    def _apply_normalized_steps_to_subsystem(
        subsystem: Subsystem,
        entries: list[tuple[int, int, bool | None]],
        *,
        actor: Member | None = None,
    ) -> list[SubsystemStepProgress]:
        """
        Atomically sync `SubsystemStepProgress` rows for `subsystem` to match `entries`:
          - Preserves `is_complete`, `completed_at`, `validated_by`, and `notes` on kept steps.
          - Blocks removing any step that already has completion/notes or linked Tasks/Deliverables.
          - Reorders cleanly via temporary offset shift without tripping `uq_substep_progress_sub_order`.
        """
        ordered = LifecycleService._validate_step_entries_for_subsystem(subsystem, entries)
        ordered = [
            (sid, idx, override)
            for idx, (sid, _req_order, override) in enumerate(ordered, start=1)
        ]
        target_ids = {sid for sid, _, _ in ordered}

        existing_rows = list(
            SubsystemStepProgress.objects.select_for_update()
            .filter(subsystem=subsystem)
            .select_related("lifecycle_step")
        )
        existing_by_step = {r.lifecycle_step_id: r for r in existing_rows}

        # Preserve sequential completion invariant: an incomplete step cannot precede a completed step.
        first_incomplete_seen: tuple[int, str] | None = None
        step_names = {
            s.id: s.name for s in LifecycleStep.objects.filter(id__in=target_ids)
        }
        for sid, seq_order, _ in ordered:
            existing_row = existing_by_step.get(sid)
            row_complete = bool(existing_row and existing_row.is_complete)
            if not row_complete:
                if first_incomplete_seen is None:
                    first_incomplete_seen = (seq_order, step_names.get(sid, f"#{sid}"))
            elif first_incomplete_seen is not None:
                inc_order, inc_name = first_incomplete_seen
                done_name = step_names.get(sid, f"#{sid}")
                raise ValidationError(
                    {
                        "steps": [
                            f"Cannot place incomplete step {inc_order} ('{inc_name}') before "
                            f"already-completed step {seq_order} ('{done_name}')."
                        ]
                    }
                )

        removed_ids = set(existing_by_step.keys()) - target_ids
        can_manage_val = (
            actor is None
            or is_system_admin(actor)
            or can_manage_subsystem_dept(actor, subsystem.org_unit_id)
        )

        # SEC-H07: Project Managers without department/team admin authority cannot bypass
        # validation gates by removing a validation step or overriding `is_validation_step_override=False`.
        if not can_manage_val:
            for r_id in removed_ids:
                row = existing_by_step[r_id]
                if row.effective_is_validation_step:
                    raise PermissionDenied(
                        "Only a system admin, owning technical team admin, or technical department head "
                        "may remove a validation step."
                    )
            steps_by_id = {s.id: s for s in LifecycleStep.objects.filter(id__in=target_ids)}
            for sid, _order, override in ordered:
                existing_row = existing_by_step.get(sid)
                base_step = steps_by_id.get(sid)
                was_val = (
                    existing_row.effective_is_validation_step
                    if existing_row is not None
                    else bool(base_step and (base_step.is_validation_step or base_step.requires_validation))
                )
                if was_val and override is False:
                    raise PermissionDenied(
                        "Only a system admin, owning technical team admin, or technical department head "
                        "may disable a validation step gate."
                    )

        if removed_ids:
            from apps.task_management.models import Deliverable
            from apps.tasks.models import Task

            has_deliv_sub_step = (
                any(f.name == "subsystem" for f in Deliverable._meta.fields)
                and any(f.name == "lifecycle_step" for f in Deliverable._meta.fields)
            )
            blocked_msgs: list[str] = []
            for r_id in sorted(removed_ids):
                row = existing_by_step[r_id]
                reasons: list[str] = []
                if row.is_complete or (row.notes or "").strip():
                    reasons.append("completed or annotated progress")
                if has_deliv_sub_step:
                    used_deliv = Deliverable.objects.filter(
                        subsystem=subsystem, lifecycle_step_id=r_id
                    ).count()
                    if used_deliv:
                        reasons.append(f"{used_deliv} linked deliverable(s)")
                used_tasks = Task.objects.filter(
                    subsystem=subsystem, lifecycle_step_id=r_id
                ).count()
                if used_tasks:
                    reasons.append(f"{used_tasks} linked task(s)")
                if reasons:
                    blocked_msgs.append(f"'{row.lifecycle_step.name}': " + ", ".join(reasons))

            if blocked_msgs:
                raise ValidationError(
                    {
                        "steps": [
                            "Cannot remove lifecycle step(s) already in use on this subsystem: "
                            + "; ".join(blocked_msgs)
                        ]
                    }
                )

            SubsystemStepProgress.objects.filter(
                subsystem=subsystem,
                lifecycle_step_id__in=removed_ids,
            ).delete()

        # Temporarily bump kept rows' step_order out of collision range before applying final order
        kept_ids = [r.id for sid, r in existing_by_step.items() if sid in target_ids]
        if kept_ids:
            max_existing = max((r.step_order for r in existing_rows), default=0)
            offset = max(max_existing, len(ordered)) + 1000
            SubsystemStepProgress.objects.filter(id__in=kept_ids).update(
                step_order=F("step_order") + offset
            )

        to_create: list[SubsystemStepProgress] = []
        for sid, order, override in ordered:
            if sid in existing_by_step:
                SubsystemStepProgress.objects.filter(pk=existing_by_step[sid].pk).update(
                    step_order=order,
                    is_validation_step_override=override,
                    updated_at=timezone.now(),
                )
            else:
                to_create.append(
                    SubsystemStepProgress(
                        subsystem=subsystem,
                        lifecycle_step_id=sid,
                        step_order=order,
                        is_validation_step_override=override,
                    )
                )
        if to_create:
            SubsystemStepProgress.objects.bulk_create(to_create)

        return LifecycleService.applicable_steps_for_subsystem(subsystem)

    @staticmethod
    @transaction.atomic
    def set_subsystem_steps(
        actor: Member,
        subsystem: Subsystem,
        *,
        steps_spec: list[dict] | None = None,
        use_default: bool = False,
        custom_steps: list[dict] | None = None,
        bypass_permission: bool = False,
    ) -> list[SubsystemStepProgress]:
        """Declaratively set the exact ordered lifecycle steps for `subsystem`."""
        if not bypass_permission and not LifecycleService.can_configure_subsystem_lifecycle(
            actor, subsystem
        ):
            raise PermissionDenied(
                "Only a system admin, project manager, or authorized technical manager can configure "
                "this subsystem's lifecycle steps."
            )

        payload: dict = {}
        if use_default:
            payload["use_default"] = True
        if steps_spec is not None:
            payload["steps"] = steps_spec
        if custom_steps is not None:
            payload["custom_steps"] = custom_steps

        return LifecycleService.initialize_steps_for_subsystem(
            subsystem,
            lifecycle_spec=payload,
            actor=None if bypass_permission else actor,
        )

    @staticmethod
    @transaction.atomic
    def create_subsystem_custom_step(
        actor: Member,
        subsystem: Subsystem,
        data: dict,
    ) -> tuple[LifecycleStep, SubsystemStepProgress]:
        """Create a custom `LifecycleStep` (scoped to `subsystem.project`) and attach it to `subsystem`."""
        if not LifecycleService.can_configure_subsystem_lifecycle(actor, subsystem):
            raise PermissionDenied(
                "Only a system admin, project manager, or authorized technical manager can add "
                "custom lifecycle steps to this subsystem."
            )
        name = (data.get("name") or "").strip()
        if not name:
            raise ValidationError({"name": ["Step name is required."]})

        if SubsystemStepProgress.objects.filter(
            subsystem=subsystem, lifecycle_step__name__iexact=name
        ).exists():
            raise ValidationError(
                {"name": [f"A lifecycle step named '{name}' is already on this subsystem."]}
            )

        requested_order = data.get("step_order")
        if requested_order is not None:
            if (
                isinstance(requested_order, bool)
                or not isinstance(requested_order, int)
                or requested_order < 1
            ):
                raise ValidationError({"step_order": ["step_order must be a positive integer."]})
            if SubsystemStepProgress.objects.filter(
                subsystem=subsystem, step_order=requested_order
            ).exists():
                raise ValidationError(
                    {"step_order": [f"Step order {requested_order} is already in use on this subsystem."]}
                )
            completed_after = (
                SubsystemStepProgress.objects.filter(
                    subsystem=subsystem, step_order__gt=requested_order, is_complete=True
                )
                .select_related("lifecycle_step")
                .order_by("step_order", "id")
                .first()
            )
            if completed_after is not None:
                raise ValidationError(
                    {
                        "step_order": [
                            f"Cannot insert incomplete step at order {requested_order} before "
                            f"already-completed step {completed_after.step_order} "
                            f"('{completed_after.lifecycle_step.name}')."
                        ]
                    }
                )
            step_order = requested_order
        else:
            max_order = (
                SubsystemStepProgress.objects.filter(subsystem=subsystem).aggregate(
                    m=Max("step_order")
                )["m"]
                or 0
            )
            step_order = max_order + 1

        is_validation = bool(data.get("is_validation_step", False))
        try:
            step = LifecycleService._get_or_create_project_custom_step(
                subsystem.project,
                name=name,
                step_order=step_order,
                is_validation_step=is_validation,
            )
            override = is_validation if step.is_validation_step != is_validation else None
            row = SubsystemStepProgress.objects.create(
                subsystem=subsystem,
                lifecycle_step=step,
                step_order=step_order,
                is_validation_step_override=override,
            )
        except IntegrityError as exc:
            raise ValidationError("Could not attach custom lifecycle step to subsystem.") from exc

        return step, row

    # ------------------------------------------------------------------
    # Reference Global Default Template LifecycleStep CRUD (IsClubSystemAdmin)
    # ------------------------------------------------------------------

    @staticmethod
    @transaction.atomic
    def create_step(actor: Member, data: dict) -> LifecycleStep:
        if not is_system_admin(actor):
            raise PermissionDenied("Only system administrators can create default lifecycle steps.")
        name = (data.get("name") or "").strip()
        if not name:
            raise ValidationError({"name": ["Step name is required."]})
        step_order = data.get("step_order")
        if (
            step_order is None
            or isinstance(step_order, bool)
            or not isinstance(step_order, int)
            or step_order < 1
        ):
            raise ValidationError({"step_order": ["step_order must be a positive integer."]})
        if LifecycleStep.objects.filter(project__isnull=True, step_order=step_order).exists():
            raise ValidationError(
                {"step_order": [f"Default lifecycle step with order {step_order} already exists."]}
            )

        is_val = bool(data.get("is_validation_step", data.get("requires_validation", False)))
        try:
            step = LifecycleStep.objects.create(
                project=None,
                step_order=step_order,
                name=name,
                applies_to_ic=bool(data.get("applies_to_ic", True)),
                applies_to_ev=bool(data.get("applies_to_ev", True)),
                is_validation_step=is_val,
                requires_validation=is_val,
                is_system_seeded=False,
            )
        except IntegrityError as exc:
            raise ValidationError({"step_order": ["Lifecycle step order must be unique."]}) from exc

        return step

    @staticmethod
    @transaction.atomic
    def update_step(actor: Member, step_id: int, data: dict) -> LifecycleStep:
        if not is_system_admin(actor):
            raise PermissionDenied("Only system administrators can edit lifecycle steps.")
        step = LifecycleStep.objects.select_for_update().get(pk=step_id)
        update_fields: list[str] = []

        if "name" in data:
            new_name = (data["name"] or "").strip()
            if not new_name:
                raise ValidationError({"name": ["Step name cannot be blank."]})
            if new_name != step.name:
                step.name = new_name
                update_fields.append("name")

        if "step_order" in data:
            new_order = data["step_order"]
            if (
                new_order is None
                or isinstance(new_order, bool)
                or not isinstance(new_order, int)
                or new_order < 1
            ):
                raise ValidationError({"step_order": ["step_order must be a positive integer."]})
            if new_order != step.step_order:
                if (
                    step.project_id is None
                    and LifecycleStep.objects.filter(project__isnull=True, step_order=new_order)
                    .exclude(pk=step.pk)
                    .exists()
                ):
                    raise ValidationError(
                        {"step_order": [f"Default lifecycle step with order {new_order} already exists."]}
                    )
                step.step_order = new_order
                update_fields.append("step_order")

        if "is_validation_step" in data or "requires_validation" in data:
            val = bool(
                data["is_validation_step"]
                if "is_validation_step" in data
                else data["requires_validation"]
            )
            if val != step.is_validation_step or val != step.requires_validation:
                step.is_validation_step = val
                step.requires_validation = val
                update_fields.extend(["is_validation_step", "requires_validation"])

        if "applies_to_ic" in data:
            val = bool(data["applies_to_ic"])
            if val != step.applies_to_ic:
                step.applies_to_ic = val
                update_fields.append("applies_to_ic")

        if "applies_to_ev" in data:
            val = bool(data["applies_to_ev"])
            if val != step.applies_to_ev:
                step.applies_to_ev = val
                update_fields.append("applies_to_ev")

        if update_fields:
            step.save(update_fields=list(dict.fromkeys(update_fields)))
        return step

    @staticmethod
    @transaction.atomic
    def delete_step(actor: Member, step_id: int) -> None:
        if not is_system_admin(actor):
            raise PermissionDenied("Only system administrators can delete lifecycle steps.")
        step = LifecycleStep.objects.select_for_update().get(pk=step_id)

        blockers: list[str] = []
        in_use_count = SubsystemStepProgress.objects.filter(lifecycle_step=step).count()
        if in_use_count:
            blockers.append(f"{in_use_count} subsystem lifecycle assignment(s)")

        from apps.task_management.models import Deliverable

        if any(f.name == "lifecycle_step" for f in Deliverable._meta.fields):
            deliv_count = Deliverable.objects.filter(lifecycle_step=step).count()
            if deliv_count:
                blockers.append(f"{deliv_count} deliverable(s)")

        legacy_task_count = step.tasks.count() if hasattr(step, "tasks") else 0
        if legacy_task_count:
            blockers.append(f"{legacy_task_count} task(s)")

        if blockers:
            raise ValidationError(
                f"Cannot delete lifecycle step '{step.name}' because it is referenced by: "
                + ", ".join(blockers)
                + "."
            )

        step.delete()

    # ------------------------------------------------------------------
    # Per-Subsystem Step Progress Toggle (Strict Sequential + Notifications)
    # ------------------------------------------------------------------

    @staticmethod
    @transaction.atomic
    def toggle_step_progress(
        actor: Member,
        subsystem_id: int,
        lifecycle_step_id: int,
        is_complete: bool,
        notes: str | None = None,
    ) -> SubsystemStepProgress:
        from apps.subsystems.services.subsystem_service import SubsystemService

        sub = Subsystem.objects.select_for_update().select_related("project", "org_unit").get(
            pk=subsystem_id
        )
        step = LifecycleStep.objects.get(pk=lifecycle_step_id)

        row = (
            SubsystemStepProgress.objects.select_for_update()
            .select_related("lifecycle_step")
            .filter(subsystem=sub, lifecycle_step=step)
            .first()
        )
        if row is None:
            raise ValidationError(
                f"Lifecycle step '{step.name}' is not part of subsystem '{sub.name}'s configured lifecycle."
            )

        effective_is_validation = row.effective_is_validation_step
        is_manager = can_manage_subsystem_dept(actor, sub.org_unit_id)
        if effective_is_validation:
            if not is_manager:
                raise PermissionDenied(
                    "Only an authorized technical department head or team admin can validate this step."
                )
        else:
            if not (
                is_manager
                or is_project_manager_of(actor, sub.project)
                or is_assigned_to_subsystem(actor, sub.id)
            ):
                raise PermissionDenied(
                    "You must be actively assigned to this subsystem or authorized to manage its department."
                )

        was_complete = row.is_complete
        target_complete = bool(is_complete)

        # Enforce strict sequential lifecycle progression (1 -> 2 -> 3 -> ... and reverse rollback)
        if target_complete:
            first_incomplete_prev = (
                SubsystemStepProgress.objects.filter(
                    subsystem=sub,
                    step_order__lt=row.step_order,
                    is_complete=False,
                )
                .select_related("lifecycle_step")
                .order_by("step_order", "id")
                .first()
            )
            if first_incomplete_prev is not None:
                raise ValidationError(
                    f"Cannot complete step {row.step_order} ('{step.name}') before completing "
                    f"previous step {first_incomplete_prev.step_order} "
                    f"('{first_incomplete_prev.lifecycle_step.name}')."
                )
        else:
            completed_next = (
                SubsystemStepProgress.objects.filter(
                    subsystem=sub,
                    step_order__gt=row.step_order,
                    is_complete=True,
                )
                .select_related("lifecycle_step")
                .order_by("-step_order", "-id")
                .first()
            )
            if completed_next is not None:
                raise ValidationError(
                    f"Cannot mark step {row.step_order} ('{step.name}') incomplete while later "
                    f"step {completed_next.step_order} ('{completed_next.lifecycle_step.name}') "
                    f"is already completed."
                )

        row.is_complete = target_complete
        if row.is_complete:
            if not was_complete or row.completed_at is None:
                row.completed_at = timezone.now()
            if effective_is_validation:
                row.validated_by = actor
        else:
            row.completed_at = None
            row.validated_by = None

        if notes is not None:
            row.notes = notes

        row.save()

        if row.is_complete:
            SubsystemService.auto_activate_if_planned(
                [sub.id],
                actor=actor,
                source=SubsystemStatusSource.LIFECYCLE_STEP,
                reason=f"Lifecycle step '{step.name}' completed",
            )
            if not was_complete:
                LifecycleService._notify_step_completed(sub, row, actor)

        return row

    @staticmethod
    def _notify_step_completed(
        sub: Subsystem, row: SubsystemStepProgress, actor: Member
    ) -> None:
        """Send Project A's localized VALIDATION_SIGNED / VALIDATION_REQUESTED notifications."""
        project = sub.project
        data = {
            "subsystem": sub.name,
            "project": project.name,
            "project_id": project.pk,
            "step": row.lifecycle_step.name,
        }
        target = ("subsystem", sub.pk)

        if row.effective_is_validation_step:
            members = [
                ms.member
                for ms in MemberSubsystem.objects.filter(
                    subsystem=sub, end_date__isnull=True
                ).select_related("member")
            ]
            comm_notify.notify(
                NotificationKind.VALIDATION_SIGNED,
                members + [project.project_manager],
                target=target,
                actor=actor,
                data=data,
            )
            return

        # Check whether the next upcoming validation step is now ready for a leader's sign-off.
        all_rows = list(
            SubsystemStepProgress.objects.filter(subsystem=sub)
            .select_related("lifecycle_step")
            .order_by("step_order", "id")
        )
        next_val = next(
            (r for r in all_rows if r.step_order > row.step_order and r.effective_is_validation_step),
            None,
        )
        if next_val is None or next_val.is_complete:
            return
        if all(r.is_complete for r in all_rows if r.step_order < next_val.step_order):
            comm_notify.notify(
                NotificationKind.VALIDATION_REQUESTED,
                comm_notify.unit_leaders(sub.org_unit),
                target=target,
                actor=actor,
                data={**data, "step": next_val.lifecycle_step.name},
            )
