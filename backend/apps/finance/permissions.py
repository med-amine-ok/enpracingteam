"""DRF permissions for the Procurement Budget Planner (/api/finance/plan/*).

Policy D-5:
  - Read access: any authenticated member (transparent procurement plan).
  - Write access (items, photos, block contingency config):
      * Superuser / Club System Admin
      * Treasurer (active 'treasurer' membership)
      * Any Technical Team Admin (FS / ROV / future technical teams)
      * Any active Department Head (Club or Technical)
      * Any active Project Manager
"""
from __future__ import annotations

from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.finance.access import TREASURER_ROLE
from apps.members.access import is_club_system_admin, technical_team_admin_unit_ids
from apps.members.models import MemberRoleType, Membership
from apps.projects.models import Project, ProjectMember


def is_finance_plan_editor(user) -> bool:
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if is_club_system_admin(user) or bool(technical_team_admin_unit_ids(user)):
        return True
    if Membership.objects.filter(
        member=user,
        end_date__isnull=True,
        role__code=TREASURER_ROLE,
    ).exists():
        return True
    if Membership.objects.filter(
        member=user,
        end_date__isnull=True,
        role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
    ).exists():
        return True
    if Project.objects.filter(project_manager_id=user.pk).exists():
        return True
    if ProjectMember.objects.filter(
        member_id=user.pk, is_project_manager=True, is_active=True
    ).exists():
        return True
    return False


class IsFinancePlanEditorOrReadOnly(BasePermission):
    message = _(
        "You must be an admin, treasurer, department head, or project manager to modify the procurement budget plan."
    )

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return is_finance_plan_editor(request.user)
