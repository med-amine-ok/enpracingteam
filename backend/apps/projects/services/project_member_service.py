from __future__ import annotations

from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.communication.models import Notification, NotificationKind
from apps.members.models import Member, MemberRoleType, Membership, OrgUnit, Role
from apps.members.services import GroupSyncService
from apps.projects.models import Project, ProjectMember, ProjectMemberScope
from apps.projects.permissions import can_designate_project_manager
from apps.projects.services.project_service import LAUNCHED_STATUSES, give_manager_role


def _notify_project_member(
    *,
    recipient_id: int,
    actor: Member | None,
    project: Project,
    event: str,
    message: str,
    role_text: str = "",
) -> None:
    """Create a ranking-safe operational notification using Project A's Notification model."""
    actor_obj = actor if getattr(actor, "is_authenticated", False) else None
    if actor_obj is not None and actor_obj.pk == recipient_id:
        return
    Notification.objects.create(
        member_id=recipient_id,
        kind=NotificationKind.MESSAGE,
        actor=actor_obj,
        message=message,
        data={
            "event": event,
            "project": project.name,
            "project_id": project.id,
            **({"role": role_text} if role_text else {}),
        },
        related_entity_type="project",
        related_entity_id=project.id,
    )


class ProjectMemberService:
    """
    Domain service for scoped ProjectMember assignments and 1-active-PM synchronization
    with `Project.project_manager`.
    """

    @staticmethod
    def _resolve_pm_role_for_member(member_id: int, org_unit_id: int) -> Role | None:
        # Prefer active PM-eligible role directly on the team or on its child Team Board first.
        m = (
            Membership.objects.filter(
                Q(org_unit_id=org_unit_id) | Q(org_unit__parent_id=org_unit_id),
                member_id=member_id,
                role__can_be_project_manager=True,
                end_date__isnull=True,
            )
            .select_related("role")
            .order_by("id")
            .first()
            or Membership.objects.filter(
                member_id=member_id,
                role__can_be_project_manager=True,
                end_date__isnull=True,
            )
            .select_related("role")
            .order_by("id")
            .first()
        )
        return m.role if m is not None else None

    @classmethod
    def sync_pm_row_for_project(
        cls,
        project: Project,
        *,
        actor=None,
        preferred_role: Role | None = None,
        preferred_org_unit: OrgUnit | None = None,
    ) -> ProjectMember | None:
        """
        Ensure `ProjectMember(is_project_manager=True, is_active=True)` accurately mirrors
        `project.project_manager_id` (used by ProjectService & seed_projects) without duplicate rows.
        """
        if project.project_manager_id is None:
            ProjectMember.objects.filter(
                project=project, is_project_manager=True, is_active=True
            ).update(is_project_manager=False)
            return None

        with transaction.atomic():
            # Demote any *other* active PM row on this project
            ProjectMember.objects.filter(
                project=project,
                is_project_manager=True,
                is_active=True,
            ).exclude(member_id=project.project_manager_id).update(is_project_manager=False)

            existing = (
                ProjectMember.objects.filter(
                    project=project,
                    member_id=project.project_manager_id,
                    is_active=True,
                )
                .order_by("-is_project_manager", "id")
                .first()
            )
            pm_role = preferred_role or cls._resolve_pm_role_for_member(
                project.project_manager_id, project.org_unit_id
            )
            target_scope = (
                ProjectMemberScope.DEPARTMENT
                if preferred_org_unit is not None
                else ProjectMemberScope.PROJECT
            )

            if existing is not None:
                update_fields = []
                if not existing.is_project_manager:
                    existing.is_project_manager = True
                    update_fields.append("is_project_manager")
                if preferred_role is not None and existing.role_ref_id != preferred_role.id:
                    existing.role_ref = preferred_role
                    existing.role = preferred_role.name
                    update_fields.extend(["role_ref", "role"])
                elif existing.role_ref_id is None and pm_role is not None:
                    existing.role_ref = pm_role
                    existing.role = pm_role.name
                    update_fields.extend(["role_ref", "role"])
                elif not existing.role:
                    existing.role = pm_role.name if pm_role else "Project Manager"
                    update_fields.append("role")
                if preferred_org_unit is not None and existing.org_unit_id != preferred_org_unit.id:
                    existing.org_unit = preferred_org_unit
                    existing.scope_type = ProjectMemberScope.DEPARTMENT
                    update_fields.extend(["org_unit", "scope_type"])
                if update_fields:
                    existing.save(update_fields=list(dict.fromkeys(update_fields)) + ["updated_at"])
                return existing

            return ProjectMember.objects.create(
                project=project,
                member_id=project.project_manager_id,
                role_ref=pm_role,
                role=pm_role.name if pm_role else "Project Manager",
                scope_type=target_scope,
                org_unit=preferred_org_unit,
                is_project_manager=True,
                assigned_by=actor if getattr(actor, "is_authenticated", False) else None,
                start_date=timezone.localdate(),
                is_active=True,
            )

    @staticmethod
    def _validate_scope_and_org_unit(
        project: Project,
        scope_type: str,
        org_unit: OrgUnit | None,
        subsystem=None,
    ) -> tuple[str, OrgUnit | None]:
        if subsystem is not None:
            if subsystem.project_id != project.id:
                raise ValidationError(
                    {"subsystem_id": _("Scoped subsystem must belong to this project.")}
                )
            if org_unit is None:
                org_unit = subsystem.org_unit
            elif org_unit.id != subsystem.org_unit_id:
                raise ValidationError(
                    {"subsystem_id": _("Scoped subsystem must belong to the selected org_unit.")}
                )
            scope_type = ProjectMemberScope.SUBSYSTEM

        if org_unit is not None:
            if not org_unit.is_active:
                raise ValidationError({"org_unit_id": _("Selected org_unit is inactive.")})
            if project.is_technical and project.org_unit_id is not None:
                allowed_ids = set(project.org_unit.descendant_ids())
                if org_unit.id not in allowed_ids:
                    raise ValidationError(
                        {
                            "org_unit_id": _(
                                "Scoped org_unit must belong to this technical project's team subtree."
                            )
                        }
                    )
        elif scope_type == ProjectMemberScope.DEPARTMENT:
            raise ValidationError(
                {"org_unit_id": _("org_unit_id is required when scope_type='department'.")}
            )
        elif scope_type == ProjectMemberScope.SUBSYSTEM and subsystem is None:
            raise ValidationError(
                {"subsystem_id": _("subsystem_id is required when scope_type='subsystem'.")}
            )

        return scope_type, org_unit

    @staticmethod
    def _holds_role(member: Member | None, role: Role, org_unit: OrgUnit | None) -> bool:
        """A department shared by several Parts brings its people in the role they hold there."""
        return (
            member is not None
            and org_unit is not None
            and Membership.objects.filter(
                member=member, role=role, org_unit=org_unit, end_date__isnull=True
            ).exists()
        )

    @classmethod
    def add_member(
        cls,
        actor,
        project: Project,
        data: dict,
        *,
        notify: bool = True,
    ) -> ProjectMember:
        payload = dict(data)
        replace_pm = bool(payload.pop("replace_project_manager", False))

        member: Member | None = payload.get("member")
        role_ref: Role | None = payload.get("role_ref")
        role_text: str = (payload.get("role") or "").strip()
        scope_type: str = payload.get("scope_type") or ProjectMemberScope.PROJECT
        org_unit: OrgUnit | None = payload.get("org_unit")
        subsystem = payload.get("subsystem")
        is_pm: bool = bool(payload.get("is_project_manager", False))
        is_active: bool = bool(payload.get("is_active", True))
        start_date = payload.get("start_date") or timezone.localdate()
        end_date = payload.get("end_date")

        errors: dict[str, str] = {}
        if member is None:
            errors["member_id"] = _("member_id is required.")
        elif not member.is_active:
            errors["member_id"] = _("Selected member account is inactive.")
        if start_date and end_date and end_date < start_date:
            errors["end_date"] = _("The end date cannot be before the start date.")

        if role_ref is not None:
            from apps.members.access import is_club_system_admin, is_ranking_role

            # SEC-C01: Confidential Ranking Governance roles can NEVER be assigned via ProjectMember.
            if is_ranking_role(role_ref):
                raise PermissionDenied(_("Confidential ranking roles cannot be assigned on project rosters."))
            # SEC-C01: Only Club System Admins (or owning Tech Team Admin for own project's technical roles)
            # may assign leadership/admin roles on project rosters — never a regular Project Manager!
            if (
                role_ref.role_type in (MemberRoleType.ADMIN, MemberRoleType.HEAD_OF_DEPARTMENT)
                and actor is not None
                and not is_club_system_admin(actor)
                and not can_designate_project_manager(actor, project)
            ):
                raise PermissionDenied(
                    _("Only a club administrator or owning technical team admin may assign leadership roles.")
                )
            role_text = role_ref.name
            if role_ref.project_id is not None and role_ref.project_id not in {
                project.id,
                project.parent_project_id,
            } and not cls._holds_role(member, role_ref, org_unit):
                errors["role_ref_id"] = _(
                    "Role '%(role)s' belongs to another project and cannot be assigned here."
                ) % {"role": role_ref.name}
            if is_pm and not role_ref.can_be_project_manager:
                errors["role_ref_id"] = _(
                    "Role '%(role)s' is not eligible to be designated as Project Manager "
                    "(requires can_be_project_manager=True)."
                ) % {"role": role_ref.name}
            if (subsystem is not None or scope_type == ProjectMemberScope.SUBSYSTEM) and role_ref.role_type != MemberRoleType.MEMBER:
                errors["subsystem_id"] = _(
                    "Only roles with role_type='member' can be assigned to a subsystem; "
                    "heads of department and admins cover the whole department."
                )
        elif not role_text:
            role_text = "Project Manager" if is_pm else "Project Member"

        if errors:
            raise ValidationError(errors)

        scope_type, org_unit = cls._validate_scope_and_org_unit(
            project, scope_type, org_unit, subsystem=subsystem
        )

        if is_pm and is_active and actor is not None and not can_designate_project_manager(actor, project):
            raise PermissionDenied(
                _("Only a club administrator or the owning technical team admin may designate or swap the Project Manager.")
            )

        if end_date is not None:
            is_active = False
            is_pm = False

        # Check active PM collision
        existing_active_pms = list(
            ProjectMember.objects.filter(
                project=project, is_project_manager=True, is_active=True
            )
        )
        if is_pm and is_active and existing_active_pms and not replace_pm:
            raise ValidationError(
                {
                    "is_project_manager": _(
                        "This project already has an active Project Manager. "
                        "Pass replace_project_manager=true to swap atomically."
                    )
                }
            )

        # Duplicate active scoped assignment check
        if is_active:
            dup_qs = ProjectMember.objects.filter(
                project=project, member=member, is_active=True
            )
            if role_ref is not None:
                dup_qs = dup_qs.filter(role_ref=role_ref, org_unit=org_unit, subsystem=subsystem)
            else:
                dup_qs = dup_qs.filter(role_ref__isnull=True, role=role_text)
            if dup_qs.exists():
                raise ValidationError(
                    {
                        "detail": _(
                            "This member already has an active assignment with the same role and scope on this project."
                        )
                    }
                )

        affected_member_ids = {member.pk}
        try:
            with transaction.atomic():
                if is_pm and is_active and existing_active_pms and replace_pm:
                    for old_pm_row in existing_active_pms:
                        affected_member_ids.add(old_pm_row.member_id)
                    ProjectMember.objects.filter(
                        pk__in=[r.pk for r in existing_active_pms]
                    ).update(is_project_manager=False)

                pm_row = ProjectMember.objects.create(
                    project=project,
                    member=member,
                    role_ref=role_ref,
                    role=role_text,
                    scope_type=scope_type,
                    org_unit=org_unit,
                    subsystem=subsystem,
                    is_project_manager=is_pm,
                    assigned_by=actor if getattr(actor, "is_authenticated", False) else None,
                    start_date=start_date,
                    end_date=end_date,
                    is_active=is_active,
                )

                if is_pm and is_active:
                    if project.project_manager_id is not None:
                        affected_member_ids.add(project.project_manager_id)
                    project.project_manager = member
                    project.save(update_fields=["project_manager", "updated_at"])
                    give_manager_role(project)

                GroupSyncService.sync_members(affected_member_ids, sync_staff=True)

                if notify and is_active:
                    if is_pm:
                        _notify_project_member(
                            recipient_id=member.pk,
                            actor=actor,
                            project=project,
                            event="project_manager_designated",
                            message=f"You have been designated Project Manager of {project.name}.",
                            role_text=role_text,
                        )
                    else:
                        _notify_project_member(
                            recipient_id=member.pk,
                            actor=actor,
                            project=project,
                            event="project_member_assigned",
                            message=f"You have been assigned to {project.name} as {role_text}.",
                            role_text=role_text,
                        )
        except IntegrityError as exc:
            raise ValidationError(
                {"detail": _("Project member assignment violates uniqueness or PM constraints.")}
            ) from exc

        return pm_row

    @classmethod
    def update_member(
        cls,
        actor,
        pm_row: ProjectMember,
        data: dict,
        *,
        notify: bool = True,
    ) -> ProjectMember:
        payload = dict(data)
        replace_pm = bool(payload.pop("replace_project_manager", False))
        # Member identity on a ProjectMember assignment is immutable (same principle as SEC-11).
        payload.pop("member", None)
        project = pm_row.project

        new_role_ref = payload.get("role_ref", pm_row.role_ref)
        if "role_ref" in payload and new_role_ref is not None:
            payload["role"] = new_role_ref.name
        new_role_text = payload.get("role", pm_row.role)

        new_scope = payload.get("scope_type", pm_row.scope_type)
        new_org_unit = payload.get("org_unit", pm_row.org_unit)
        new_subsystem = payload.get("subsystem", pm_row.subsystem)
        new_start = payload.get("start_date", pm_row.start_date)
        new_end = payload.get("end_date", pm_row.end_date)
        new_is_active = payload.get("is_active", pm_row.is_active)
        new_is_pm = payload.get("is_project_manager", pm_row.is_project_manager)

        if new_end is not None and "is_active" not in payload:
            new_is_active = False
            payload["is_active"] = False
        if not new_is_active:
            new_is_pm = False
            payload["is_project_manager"] = False

        errors: dict[str, str] = {}
        if new_start and new_end and new_end < new_start:
            errors["end_date"] = _("The end date cannot be before the start date.")
        if new_role_ref is not None:
            from apps.members.access import is_club_system_admin, is_ranking_role

            if is_ranking_role(new_role_ref):
                raise PermissionDenied(_("Confidential ranking roles cannot be assigned on project rosters."))
            if (
                new_role_ref.role_type in (MemberRoleType.ADMIN, MemberRoleType.HEAD_OF_DEPARTMENT)
                and actor is not None
                and not is_club_system_admin(actor)
                and not can_designate_project_manager(actor, project)
            ):
                raise PermissionDenied(
                    _("Only a club administrator or owning technical team admin may assign leadership roles.")
                )
        if new_role_ref is not None and new_role_ref.project_id is not None and new_role_ref.project_id not in {
            project.id,
            project.parent_project_id,
        }:
            errors["role_ref_id"] = _(
                "Role '%(role)s' belongs to another project and cannot be assigned here."
            ) % {"role": new_role_ref.name}
        if new_is_pm and new_role_ref is not None and not new_role_ref.can_be_project_manager:
            errors["role_ref_id"] = _(
                "Role '%(role)s' is not eligible to be designated as Project Manager."
            ) % {"role": new_role_ref.name}
        if (
            (new_subsystem is not None or new_scope == ProjectMemberScope.SUBSYSTEM)
            and new_role_ref is not None
            and new_role_ref.role_type != MemberRoleType.MEMBER
        ):
            errors["subsystem_id"] = _(
                "Only roles with role_type='member' can be assigned to a subsystem; "
                "heads of department and admins cover the whole department."
            )
        if errors:
            raise ValidationError(errors)

        new_scope, new_org_unit = cls._validate_scope_and_org_unit(
            project, new_scope, new_org_unit, subsystem=new_subsystem
        )
        payload["scope_type"] = new_scope
        payload["org_unit"] = new_org_unit

        pm_flag_changing = (new_is_pm != pm_row.is_project_manager) or (
            pm_row.is_project_manager and not new_is_active
        )
        if pm_flag_changing and actor is not None and not can_designate_project_manager(actor, project):
            raise PermissionDenied(
                _("Only a club administrator or the owning technical team admin may change or demote the Project Manager.")
            )

        # Cannot demote/deactivate the sole active PM of an active/launched project
        if (
            pm_row.is_project_manager
            and pm_row.is_active
            and (not new_is_pm or not new_is_active)
            and project.status in LAUNCHED_STATUSES
        ):
            raise ValidationError(
                {
                    "is_project_manager": _(
                        "Cannot demote or deactivate the sole active Project Manager of a launched project. "
                        "Designate a replacement with replace_project_manager=true first."
                    )
                }
            )

        other_active_pms = list(
            ProjectMember.objects.filter(
                project=project, is_project_manager=True, is_active=True
            ).exclude(pk=pm_row.pk)
        )
        if new_is_pm and new_is_active and other_active_pms and not replace_pm:
            raise ValidationError(
                {
                    "is_project_manager": _(
                        "This project already has an active Project Manager. "
                        "Pass replace_project_manager=true to swap atomically."
                    )
                }
            )

        affected_member_ids = {pm_row.member_id}
        try:
            with transaction.atomic():
                if new_is_pm and new_is_active and other_active_pms and replace_pm:
                    for r in other_active_pms:
                        affected_member_ids.add(r.member_id)
                    ProjectMember.objects.filter(
                        pk__in=[r.pk for r in other_active_pms]
                    ).update(is_project_manager=False)

                for field, value in payload.items():
                    setattr(pm_row, field, value)
                pm_row.role = new_role_text
                pm_row.save()

                if new_is_pm and new_is_active:
                    if project.project_manager_id is not None:
                        affected_member_ids.add(project.project_manager_id)
                    project.project_manager_id = pm_row.member_id
                    project.save(update_fields=["project_manager", "updated_at"])
                    give_manager_role(project)
                elif pm_flag_changing and project.project_manager_id == pm_row.member_id:
                    project.project_manager = None
                    project.save(update_fields=["project_manager", "updated_at"])

                GroupSyncService.sync_members(affected_member_ids, sync_staff=True)

                if notify and pm_flag_changing and new_is_pm and new_is_active:
                    _notify_project_member(
                        recipient_id=pm_row.member_id,
                        actor=actor,
                        project=project,
                        event="project_manager_designated",
                        message=f"You have been designated Project Manager of {project.name}.",
                        role_text=new_role_text,
                    )
        except IntegrityError as exc:
            raise ValidationError(
                {"detail": _("Project member update violates uniqueness or PM constraints.")}
            ) from exc

        return pm_row

    @classmethod
    def remove_member(
        cls, actor, pm_row: ProjectMember, *, end_date: date | None = None
    ) -> ProjectMember:
        """Soft-end an active ProjectMember assignment (preserving project history)."""
        project = pm_row.project
        if pm_row.is_project_manager and pm_row.is_active:
            if actor is not None and not can_designate_project_manager(actor, project):
                raise PermissionDenied(
                    _("Only a club administrator or the owning technical team admin may remove the Project Manager.")
                )
            if project.status in LAUNCHED_STATUSES:
                raise ValidationError(
                    {
                        "detail": _(
                            "Cannot remove the active Project Manager from a launched project. "
                            "Swap in a replacement Project Manager first."
                        )
                    }
                )

        effective_end = end_date or timezone.localdate()
        if pm_row.start_date and effective_end < pm_row.start_date:
            effective_end = pm_row.start_date

        with transaction.atomic():
            was_pm = pm_row.is_project_manager
            pm_row.is_active = False
            pm_row.is_project_manager = False
            pm_row.end_date = effective_end
            pm_row.save(update_fields=["is_active", "is_project_manager", "end_date", "updated_at"])

            if was_pm and project.project_manager_id == pm_row.member_id:
                project.project_manager = None
                project.save(update_fields=["project_manager", "updated_at"])

            GroupSyncService.sync_member(pm_row.member_id, sync_staff=True)

        return pm_row
