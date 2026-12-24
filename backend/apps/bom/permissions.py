"""
Subtree-scoped DRF permissions and authorization helpers for apps.bom.

SECURITY INVARIANTS:
  - Never relies on bare `is_staff` or Django group 'Admins'.
  - Strictly enforces FS <-> ROV cross-team isolation via `is_technical_team_admin_for_org`
    and `is_club_system_admin`.
  - Allows collaborative multi-department editing in draft BOMs:
      * BomManager (Superuser, Club Board Admin, Target Technical Team Admin, Project Manager):
        full BOM management (create, edit header/sections/assemblies/lines/items, submit,
        create revisions, generate purchase requests).
      * BomApprover (same authority as BomManager): approve / request changes.
      * BomDeptEditor (Technical / Club Department Head of an owning or participating dept):
        edit assemblies, lines, and cost items scoped to their own department on the project.
      * BomContributor (Assigned Subsystem Engineer on an active MemberSubsystem):
        edit lines and P/M/F/T cost items on their assigned subsystem while BOM is draft.
"""
from __future__ import annotations

from rest_framework.permissions import BasePermission

from apps.bom.models import BomAssembly, BomCostItem, BomDocument, BomLine, BomSection
from apps.members.access import (
    is_club_system_admin,
    is_technical_team_admin_for_org,
    technical_team_admin_unit_ids,
)
from apps.members.models import MemberRoleType, Membership
from apps.projects.models import Project
from apps.projects.permissions import is_project_manager_of
from apps.subsystems.permissions import is_assigned_to_subsystem
from apps.task_management.models import ProjectDepartment


def is_any_technical_team_admin(user) -> bool:
    return bool(technical_team_admin_unit_ids(user))


def _headed_org_unit_ids(user) -> set[int]:
    if not user or not user.is_authenticated:
        return set()
    return set(
        Membership.objects.filter(
            member=user,
            role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
            end_date__isnull=True,
        ).values_list("org_unit_id", flat=True)
    )


def _is_head_of_org(user, org_unit_id: int | None) -> bool:
    if not user or not user.is_authenticated or org_unit_id is None:
        return False
    if user.is_superuser:
        return True
    return Membership.objects.filter(
        member=user,
        org_unit_id=org_unit_id,
        role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
        end_date__isnull=True,
    ).exists()


def _project_participating_org_ids(project: Project) -> set[int]:
    """Return OrgUnit IDs actively participating in `project` (its departments + owning org unit)."""
    ids = set(
        ProjectDepartment.objects.filter(project_id=project.id).values_list("org_unit_id", flat=True)
    )
    if project.org_unit_id is not None:
        ids.add(project.org_unit_id)
        # Also include direct child departments of the project's technical team if no ProjectDepartment rows exist
        if not ProjectDepartment.objects.filter(project_id=project.id).exists():
            ids.update(project.org_unit.children.filter(is_active=True).values_list("id", flat=True))
    return ids


def is_bom_manager(user, project: Project | None) -> bool:
    """
    Return True if `user` has full BOM management authority over `project`:
      - Superuser or Club Board Admin
      - Project Manager of `project` (or its parent program project, e.g. fs-2027)
      - Technical Team Admin strictly for `project.org_unit`'s owning team (FS <-> ROV isolated!)
    """
    if not user or not user.is_authenticated:
        return False
    if is_club_system_admin(user):
        return True
    if project is None:
        return False
    if is_project_manager_of(user, project):
        return True
    if project.parent_project_id and is_project_manager_of(user, project.parent_project):
        return True
    if project.org_unit_id and is_technical_team_admin_for_org(user, project.org_unit_id):
        return True
    return False


def is_bom_approver(user, project: Project | None) -> bool:
    """Same subtree-scoped leadership authority as `is_bom_manager`."""
    return is_bom_manager(user, project)


def is_bom_dept_editor_or_manager(
    user,
    project: Project | None,
    target_org_unit_id: int | None = None,
    *,
    allow_unassigned: bool = True,
) -> bool:
    """
    Return True if `user` is a BOM Manager on `project` OR an active Department Head
    scoped strictly to `target_org_unit_id` (which must participate in `project`),
    or—when `target_org_unit_id` is None and `allow_unassigned=True`—heads a department
    participating in `project`.
    """
    if not user or not user.is_authenticated or project is None:
        return False
    if is_bom_manager(user, project):
        return True
    participating = _project_participating_org_ids(project)
    if target_org_unit_id is not None:
        return target_org_unit_id in participating and _is_head_of_org(user, target_org_unit_id)
    if not allow_unassigned:
        return False
    user_headed = _headed_org_unit_ids(user)
    return bool(user_headed & participating)


def is_bom_contributor_or_manager(
    user,
    project: Project | None,
    target_org_unit_id: int | None = None,
    target_subsystem_id: int | None = None,
) -> bool:
    """
    Return True if `user` can edit BOM lines & P/M/F/T cost items:
      - BOM Manager on `project`
      - Department Head of the target (or participating unassigned) department
      - Actively assigned Subsystem Engineer (`MemberSubsystem`) on `target_subsystem_id`
        belonging to `project`!
    """
    if not user or not user.is_authenticated or project is None:
        return False
    if is_bom_dept_editor_or_manager(user, project, target_org_unit_id=target_org_unit_id):
        return True
    if target_subsystem_id is not None:
        from apps.subsystems.models import Subsystem

        if Subsystem.objects.filter(pk=target_subsystem_id, project_id=project.id).exists():
            return is_assigned_to_subsystem(user, target_subsystem_id)
    return False


def can_manage_any_bom(user) -> bool:
    """Coarse view-level gate before object-level verification."""
    if not user or not user.is_authenticated:
        return False
    if is_club_system_admin(user) or is_any_technical_team_admin(user):
        return True
    from apps.projects.models import ProjectMember

    if Project.objects.filter(project_manager_id=user.pk).exists():
        return True
    return ProjectMember.objects.filter(
        member_id=user.pk, is_project_manager=True, is_active=True
    ).exists()


def resolve_bom_context(obj) -> tuple[Project | None, int | None, int | None]:
    """
    Extract `(project, effective_owner_org_unit_id, effective_subsystem_id)`
    from any BOM hierarchy object.
    """
    if isinstance(obj, Project):
        return obj, None, None
    if isinstance(obj, BomDocument):
        return obj.project, None, None
    if isinstance(obj, BomSection):
        return obj.bom.project, None, None
    if isinstance(obj, BomAssembly):
        return obj.section.bom.project, obj.owner_org_unit_id, obj.subsystem_id
    if isinstance(obj, BomLine):
        asm = obj.assembly
        eff_org = obj.owner_org_unit_id or asm.owner_org_unit_id
        eff_sub = obj.subsystem_id or asm.subsystem_id
        return asm.section.bom.project, eff_org, eff_sub
    if isinstance(obj, BomCostItem):
        line = obj.bom_line
        asm = line.assembly
        eff_org = line.owner_org_unit_id or asm.owner_org_unit_id
        eff_sub = line.subsystem_id or asm.subsystem_id
        return asm.section.bom.project, eff_org, eff_sub
    return getattr(obj, "project", None), None, None


class IsBomManager(BasePermission):
    message = "You must be a club admin, owning technical team admin, or project manager for this BOM."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        project, _, _ = resolve_bom_context(obj)
        return is_bom_manager(request.user, project)


class IsBomApprover(BasePermission):
    message = "You are not authorized to approve or request changes on this BOM."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        project, _, _ = resolve_bom_context(obj)
        return is_bom_approver(request.user, project)


class IsBomDeptEditorOrManager(BasePermission):
    message = "You must be a BOM manager or head of the owning department on this project."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        project, org_id, _ = resolve_bom_context(obj)
        return is_bom_dept_editor_or_manager(request.user, project, target_org_unit_id=org_id)


class IsBomContributorOrManager(BasePermission):
    message = "You must be a BOM manager, owning department head, or assigned subsystem engineer."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        project, org_id, sub_id = resolve_bom_context(obj)
        return is_bom_contributor_or_manager(
            request.user,
            project,
            target_org_unit_id=org_id,
            target_subsystem_id=sub_id,
        )


def can_manage_rate_catalog(user, project: Project | None = None) -> bool:
    """
    SEC-M06: Global rate catalog items (project is None) are restricted strictly to
    Club System Administrators (preventing cross-team tampering between FS and MATE ROV).
    Project-scoped rate catalog items: BOM Manager for that specific project.
    """
    if not user or not user.is_authenticated:
        return False
    if project is None:
        return is_club_system_admin(user)
    return is_bom_manager(user, project)
