"""
MemberSubsystemService — manages engineer assignments to technical Subsystems,
atomic transitions across subsystems, home Membership.subsystem synchronization,
and rich historical timeline queries (preserving complete audit history).

Domain invariants:
  - Member must be active and hold an active `Membership` in `subsystem.org_unit`.
  - No duplicate active assignment for the same `(subsystem, member)` pair (DB partial unique).
  - Unassigning NEVER deletes history: it soft-ends `end_date` and syncs `Membership.subsystem`.
  - Transitioning atomically ends the source assignment and creates the target assignment
    in a single DB transaction (checking permissions on BOTH source and target departments).
"""
from __future__ import annotations

from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.communication.models import Notification, NotificationKind
from apps.members.models import Member, MemberRoleType, Membership
from apps.subsystems.models import (
    MemberLevel,
    MemberSubsystem,
    Subsystem,
    SubsystemStatus,
    SubsystemStatusHistory,
)
from apps.subsystems.permissions import can_manage_subsystem_dept
from apps.subsystems.services.subsystem_service import SubsystemService


def _sync_home_subsystem(member_id: int, org_unit_id: int, preferred_subsystem_id: int | None = None) -> None:
    """Keep active Membership.subsystem aligned with the engineer's active subsystem in `org_unit_id`."""
    membership = (
        Membership.objects.filter(
            member_id=member_id,
            org_unit_id=org_unit_id,
            end_date__isnull=True,
        )
        .order_by("-is_primary", "id")
        .first()
    )
    if membership is None:
        return

    if preferred_subsystem_id is not None:
        if membership.subsystem_id != preferred_subsystem_id:
            membership.subsystem_id = preferred_subsystem_id
            membership.save(update_fields=["subsystem"])
        return

    # Otherwise, pick the most recent active assignment in this org_unit (or None if none left).
    latest = (
        MemberSubsystem.objects.filter(
            member_id=member_id,
            subsystem__org_unit_id=org_unit_id,
            end_date__isnull=True,
        )
        .order_by("-id")
        .first()
    )
    target_id = latest.subsystem_id if latest is not None else None
    if membership.subsystem_id != target_id:
        membership.subsystem_id = target_id
        membership.save(update_fields=["subsystem"])


class MemberSubsystemService:
    """Service layer for MemberSubsystem lifecycle, transitions, and historical queries."""

    @staticmethod
    @transaction.atomic
    def assign(
        actor: Member,
        subsystem_id: int,
        member_id: int,
        member_level: str = MemberLevel.MAIN,
        start_date: date | None = None,
        note: str = "",
        *,
        bypass_dept_permission: bool = False,
    ) -> MemberSubsystem:
        sub = Subsystem.objects.select_related("project", "org_unit").get(pk=subsystem_id)
        if not bypass_dept_permission and not can_manage_subsystem_dept(actor, sub.org_unit_id):
            raise PermissionDenied(
                "You must be a Technical Team admin or the head of this technical department."
            )

        try:
            member = Member.objects.get(pk=member_id)
        except Member.DoesNotExist as exc:
            raise ValidationError({"member_id": ["Member does not exist."]}) from exc

        if not member.is_active:
            raise ValidationError({"member_id": ["Cannot assign an inactive member to a subsystem."]})

        if member_level not in MemberLevel.values:
            raise ValidationError(
                {"member_level": [f"Invalid member_level '{member_level}'. Allowed: main, junior."]}
            )

        dept_memberships = Membership.objects.filter(
            member=member,
            org_unit_id=sub.org_unit_id,
            end_date__isnull=True,
        )
        if not dept_memberships.exists():
            raise ValidationError(
                {
                    "member_id": [
                        f"Member '{member}' does not hold an active membership in '{sub.org_unit.name}'."
                    ]
                }
            )
        if not dept_memberships.filter(role__role_type=MemberRoleType.MEMBER).exists():
            raise ValidationError(
                {
                    "member_id": [
                        f"Only members (role_type='member') can be assigned to a subsystem; "
                        f"'{member}' leads or administers the whole department '{sub.org_unit.name}'."
                    ]
                }
            )

        if MemberSubsystem.objects.filter(
            subsystem=sub, member=member, end_date__isnull=True
        ).exists():
            raise ValidationError(
                {"member_id": [f"Member '{member}' is already actively assigned to '{sub.name}'."]}
            )

        eff_start = start_date or timezone.localdate()
        if MemberSubsystem.objects.filter(
            subsystem=sub, member=member, start_date=eff_start
        ).exists():
            raise ValidationError(
                {
                    "start_date": [
                        f"An assignment for '{member}' on '{sub.name}' starting {eff_start} already exists."
                    ]
                }
            )

        try:
            ms = MemberSubsystem.objects.create(
                subsystem=sub,
                member=member,
                member_level=member_level,
                start_date=eff_start,
                end_date=None,
                note=(note or "").strip()[:255],
            )
        except IntegrityError as exc:
            raise ValidationError("Could not create subsystem assignment due to constraint violation.") from exc

        _sync_home_subsystem(member.id, sub.org_unit_id, preferred_subsystem_id=sub.id)

        if actor is not None and member.id != actor.id:
            Notification.objects.create(
                member=member,
                kind=NotificationKind.MESSAGE,
                actor=actor,
                message=f"You have been assigned to subsystem '{sub.name}' ({sub.project.name}) as {member_level}.",
                data={
                    "event": "subsystem_assigned",
                    "subsystem": sub.name,
                    "subsystem_id": sub.id,
                    "project": sub.project.name,
                    "project_id": sub.project_id,
                    "member_level": member_level,
                },
                related_entity_type="subsystem",
                related_entity_id=sub.id,
            )

        return ms

    @staticmethod
    @transaction.atomic
    def update_assignment(actor: Member, assignment_id: int, data: dict) -> MemberSubsystem:
        ms = MemberSubsystem.objects.select_for_update().select_related(
            "subsystem__org_unit", "member"
        ).get(pk=assignment_id)

        if not can_manage_subsystem_dept(actor, ms.subsystem.org_unit_id):
            raise PermissionDenied(
                "You must be a Technical Team admin or the head of this technical department."
            )

        update_fields: list[str] = []

        if "member_level" in data:
            lvl = data["member_level"]
            if lvl not in MemberLevel.values:
                raise ValidationError(
                    {"member_level": [f"Invalid member_level '{lvl}'. Allowed: main, junior."]}
                )
            if lvl != ms.member_level:
                ms.member_level = lvl
                update_fields.append("member_level")

        if "start_date" in data:
            new_start = data["start_date"]
            if ms.end_date is not None and new_start is not None and ms.end_date < new_start:
                raise ValidationError({"start_date": ["start_date cannot be after end_date."]})
            if new_start != ms.start_date:
                ms.start_date = new_start
                update_fields.append("start_date")

        if "note" in data:
            new_note = (data["note"] or "").strip()[:255]
            if new_note != ms.note:
                ms.note = new_note
                update_fields.append("note")

        if update_fields:
            try:
                ms.save(update_fields=update_fields)
            except IntegrityError as exc:
                raise ValidationError("Could not update assignment due to duplicate start_date.") from exc

        return ms

    @staticmethod
    @transaction.atomic
    def unassign(
        actor: Member,
        assignment_id: int,
        end_date: date | None = None,
        note: str = "",
    ) -> MemberSubsystem:
        ms = MemberSubsystem.objects.select_for_update().select_related(
            "subsystem__org_unit", "member"
        ).get(pk=assignment_id)

        if not can_manage_subsystem_dept(actor, ms.subsystem.org_unit_id):
            raise PermissionDenied(
                "You must be a Technical Team admin or the head of this technical department."
            )

        if ms.end_date is not None:
            raise ValidationError("This subsystem assignment has already ended.")

        eff_end = end_date or timezone.localdate()
        if ms.start_date is not None and eff_end < ms.start_date:
            raise ValidationError({"end_date": ["end_date cannot precede start_date."]})

        ms.end_date = eff_end
        update_fields = ["end_date"]
        cleaned_note = (note or "").strip()
        if cleaned_note:
            ms.note = f"{ms.note} | {cleaned_note}"[:255] if ms.note else cleaned_note[:255]
            update_fields.append("note")

        ms.save(update_fields=update_fields)
        _sync_home_subsystem(ms.member_id, ms.subsystem.org_unit_id, preferred_subsystem_id=None)
        return ms

    @staticmethod
    @transaction.atomic
    def transition(
        actor: Member,
        assignment_id: int,
        to_subsystem_id: int,
        *,
        member_level: str | None = None,
        transition_date: date | None = None,
        note: str = "",
    ) -> tuple[MemberSubsystem, MemberSubsystem]:
        """Atomically soft-end current assignment and open a new active assignment on `to_subsystem_id`."""
        old_ms = MemberSubsystem.objects.select_for_update().select_related(
            "subsystem__org_unit", "subsystem__project", "member"
        ).get(pk=assignment_id)

        if old_ms.end_date is not None:
            raise ValidationError("Cannot transition an assignment that has already ended.")

        if old_ms.subsystem_id == to_subsystem_id:
            raise ValidationError(
                {"to_subsystem_id": ["Target subsystem must differ from current subsystem."]}
            )

        try:
            target_sub = Subsystem.objects.select_related("project", "org_unit").get(pk=to_subsystem_id)
        except Subsystem.DoesNotExist as exc:
            raise ValidationError({"to_subsystem_id": ["Target subsystem does not exist."]}) from exc

        if not (
            can_manage_subsystem_dept(actor, old_ms.subsystem.org_unit_id)
            and can_manage_subsystem_dept(actor, target_sub.org_unit_id)
        ):
            raise PermissionDenied(
                "You must be authorized to manage both the source and target subsystem departments."
            )

        t_date = transition_date or timezone.localdate()
        if old_ms.start_date is not None and t_date < old_ms.start_date:
            raise ValidationError(
                {"transition_date": ["transition_date cannot precede current assignment start_date."]}
            )

        end_note = (note or "").strip() or f"Transitioned to {target_sub.name}"
        old_ms.end_date = t_date
        old_ms.note = f"{old_ms.note} | {end_note}"[:255] if old_ms.note else end_note[:255]
        old_ms.save(update_fields=["end_date", "note"])

        target_level = member_level or old_ms.member_level
        new_note = (note or "").strip() or f"Transitioned from {old_ms.subsystem.name}"
        new_ms = MemberSubsystemService.assign(
            actor=actor,
            subsystem_id=target_sub.id,
            member_id=old_ms.member_id,
            member_level=target_level,
            start_date=t_date,
            note=new_note,
            bypass_dept_permission=True,
        )

        # If source org_unit differs from target org_unit, also refresh source home subsystem
        if old_ms.subsystem.org_unit_id != target_sub.org_unit_id:
            _sync_home_subsystem(old_ms.member_id, old_ms.subsystem.org_unit_id, preferred_subsystem_id=None)

        return old_ms, new_ms

    @staticmethod
    def get_active_incomplete_subsystems(member_id: int) -> list[MemberSubsystem]:
        """Return active MemberSubsystem rows whose subsystem is NOT complete."""
        return list(
            MemberSubsystem.objects.filter(
                member_id=member_id,
                end_date__isnull=True,
            )
            .exclude(subsystem__status=SubsystemStatus.COMPLETE)
            .select_related("subsystem__project", "subsystem__org_unit")
            .order_by("subsystem__project_id", "subsystem__name")
        )

    @staticmethod
    def get_member_history(member_id: int) -> list[dict]:
        """Return complete active + historical subsystem timeline with status-at-end and progress %."""
        rows = list(
            MemberSubsystem.objects.filter(member_id=member_id)
            .select_related("subsystem__project", "subsystem__org_unit", "member")
            .order_by("-start_date", "-id")
        )
        if not rows:
            return []

        sub_ids = {r.subsystem_id for r in rows}
        subs = [r.subsystem for r in rows]
        progress_map = SubsystemService.compute_progress_map(subs)

        # Fetch all status histories for these subsystems in 1 query for O(1) status-at-end resolution.
        hist_by_sub: dict[int, list[SubsystemStatusHistory]] = {}
        for h in SubsystemStatusHistory.objects.filter(subsystem_id__in=sub_ids).order_by(
            "subsystem_id", "changed_at", "id"
        ):
            hist_by_sub.setdefault(h.subsystem_id, []).append(h)

        entries: list[dict] = []
        for ms in rows:
            sub = ms.subsystem
            prog = progress_map.get(
                sub.id, {"completed_steps": 0, "total_steps": 0, "progress_pct": 0.0}
            )
            status_at_end: str | None = None
            if ms.end_date is not None:
                matched = None
                for h in hist_by_sub.get(sub.id, ()):
                    if h.changed_at.date() <= ms.end_date:
                        matched = h.to_status
                    else:
                        break
                status_at_end = matched or sub.status

            entries.append(
                {
                    "assignment_id": ms.id,
                    "subsystem_id": sub.id,
                    "subsystem_code": sub.code,
                    "subsystem_name": sub.name,
                    "project_id": sub.project_id,
                    "project_name": sub.project.name,
                    "org_unit_id": sub.org_unit_id,
                    "org_unit_name": sub.org_unit.name,
                    "member_level": ms.member_level,
                    "start_date": ms.start_date,
                    "end_date": ms.end_date,
                    "is_active": ms.end_date is None,
                    "note": ms.note,
                    "current_subsystem_status": sub.status,
                    "subsystem_status_at_end": status_at_end,
                    "completed_steps": prog["completed_steps"],
                    "total_steps": prog["total_steps"],
                    "progress_pct": prog["progress_pct"],
                }
            )
        return entries
