"""Unified RBAC helpers and DRF permission classes for apps.subsystems.

Guarantees strict team-subtree isolation (SEC-03):
  - Club System Admins (superuser, Admins group, Board, Team Manager, IS Lead) may manage any subsystem.
  - Technical Team Admins (e.g. FS Team Lead / ROV Team Lead holding an ADMIN role on their team root)
    may manage subsystems ONLY inside their own technical team subtree (FS <-> ROV strictly isolated).
  - Active Technical Department Heads (HEAD_OF_DEPARTMENT / leadership role on that technical department,
    excluding auto-synced `executive-bureau-member`) may manage subsystems strictly in their own department.
  - Designated Project Managers may update subsystem status, configure subsystem lifecycle steps, and tick
    non-validation steps on their project's subsystems, while validation gates stay restricted to unit
    leaders / team admins / club admins.
"""
from __future__ import annotations

from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.members.access import (
    BUREAU_MEMBER_ROLE,
    is_club_system_admin,
    is_technical_team_admin_for_org,
)
from apps.members.models import (
    MemberRoleType,
    Membership,
    OrgUnit,
    OrgUnitType,
)
from apps.projects.access import work_access_for
from apps.projects.permissions import is_project_manager_of
from apps.subsystems.models import MemberSubsystem, Subsystem


def is_system_admin(user) -> bool:
    """Alias for Club System Admin (superuser, Admins group, governing club roles)."""
    return is_club_system_admin(user)


def can_manage_subsystem_dept(user, org_unit_id: int | None) -> bool:
    """
    True iff `user` is authorized to manage subsystems belonging to technical department `org_unit_id`:
      1. Club System Admin; OR
      2. Technical Team Admin of `org_unit_id`'s owning technical team (FS <-> ROV isolated); OR
      3. Active leader (HEAD_OF_DEPARTMENT or leadership role, excluding auto-synced Executive Bureau
         membership) directly on `org_unit_id` (or on an ancestor unit of `org_unit_id` inside the
         same technical team, e.g., an FS Team leadership role on `fs-team`).
    """
    if not user or not getattr(user, "is_authenticated", False) or not org_unit_id:
        return False
    if is_club_system_admin(user):
        return True
    if is_technical_team_admin_for_org(user, org_unit_id):
        return True

    unit = OrgUnit.objects.select_related("parent").filter(pk=org_unit_id).first()
    if unit is None:
        return False

    # Collect target dept and its technical-team ancestor (if any) without climbing into club-wide units.
    scoped_unit_ids = {unit.pk}
    team = unit.owning_technical_team()
    if team is not None:
        scoped_unit_ids.add(team.pk)

    return (
        Membership.objects.filter(
            member=user,
            end_date__isnull=True,
            org_unit_id__in=scoped_unit_ids,
        )
        .filter(Q(role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT) | Q(role__is_leadership=True))
        .exclude(role__code=BUREAU_MEMBER_ROLE)
        .exists()
    )


def can_edit_subsystem_status(user, subsystem: Subsystem) -> bool:
    """Status transitions: authorized dept/team/club managers OR the project's Project Manager."""
    if not user or not getattr(user, "is_authenticated", False):
        return False
    return can_manage_subsystem_dept(user, subsystem.org_unit_id) or is_project_manager_of(
        user, subsystem.project
    )


def has_any_subsystem_management_scope(user) -> bool:
    """Coarse view-level check before object/payload department inspection."""
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if is_club_system_admin(user):
        return True
    return (
        Membership.objects.filter(
            member=user,
            end_date__isnull=True,
            org_unit__is_active=True,
        )
        .filter(
            org_unit__type__in=(
                OrgUnitType.TECHNICAL_DEPARTMENT,
                OrgUnitType.TECHNICAL_TEAM,
            )
        )
        .filter(
            Q(role__role_type__in=(MemberRoleType.ADMIN, MemberRoleType.HEAD_OF_DEPARTMENT))
            | Q(role__is_leadership=True)
        )
        .exclude(role__code=BUREAU_MEMBER_ROLE)
        .exists()
    )


def is_assigned_to_subsystem(user, subsystem_id: int | None) -> bool:
    """True iff `user` has an active MemberSubsystem assignment on `subsystem_id`."""
    if not user or not getattr(user, "is_authenticated", False) or not subsystem_id:
        return False
    return MemberSubsystem.objects.filter(
        subsystem_id=subsystem_id,
        member=user,
        end_date__isnull=True,
    ).exists()


def _extract_subsystem(obj) -> Subsystem | None:
    if isinstance(obj, Subsystem):
        return obj
    sub = getattr(obj, "subsystem", None)
    if isinstance(sub, Subsystem):
        return sub
    return None


class SubsystemPermission(BasePermission):
    """Legacy ViewSet permission: status changes need edit right; steps are checked per step."""

    def has_object_permission(self, request, view, subsystem):
        if request.method in SAFE_METHODS or getattr(view, "action", None) == "step":
            return True
        self.message = _("You cannot change this subsystem.")
        return can_edit_subsystem_status(request.user, subsystem) or work_access_for(
            request
        ).can_edit_subsystem(subsystem)


class IsClubSystemAdmin(BasePermission):
    """Restricted strictly to Club System Administrators (global catalog operations)."""

    message = _("Only club system administrators can perform this action.")

    def has_permission(self, request, view):
        return is_club_system_admin(request.user)


class IsSubsystemManager(BasePermission):
    """Authorized Club System Admin, owning Technical Team Admin, or active Technical Dept Head."""

    message = _("You must be a club admin, owning technical team admin, or head of this department.")

    def has_permission(self, request, view):
        return has_any_subsystem_management_scope(request.user)

    def has_object_permission(self, request, view, obj):
        sub = _extract_subsystem(obj)
        if sub is None:
            return is_club_system_admin(request.user)
        return can_manage_subsystem_dept(request.user, sub.org_unit_id)


class IsSubsystemStatusEditor(BasePermission):
    """Authorized Subsystem Manager OR the project's designated Project Manager."""

    message = _("You cannot change the status of this subsystem.")

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        sub = _extract_subsystem(obj)
        if sub is None:
            return is_club_system_admin(request.user)
        return can_edit_subsystem_status(request.user, sub)


class IsAssignedToSubsystemOrManager(BasePermission):
    """Active assignee on the subsystem, project manager, or authorized Subsystem Manager."""

    message = _("You must be assigned to this subsystem or authorized to manage it.")

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        sub = _extract_subsystem(obj)
        if sub is None:
            return is_club_system_admin(request.user)
        return (
            can_edit_subsystem_status(request.user, sub)
            or is_assigned_to_subsystem(request.user, sub.pk)
        )
