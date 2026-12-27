"""
Custom DRF permissions for ENP Racing Team unified RBAC.

Strict separation of Club System Admins vs Technical-Team Subtree Admins (SEC-03 + Decision 1):
  - IsClubSystemAdmin / IsSystemAdmin: Django superuser, Admins group, Board of Directors (ADMIN),
    Information Systems Lead, or explicit `RoleCapability.SYSTEM_ADMIN`. NEVER granted by auto-synced
    `executive-bureau-member`, `treasurer`, or technical-team roles (including `team-manager`).
  - IsDepartmentHeadClub / IsDepartmentHeadTechnical / IsDepartmentHead:
    active `head_of_department` role on an active unit in the corresponding scope.
  - RankingStealthPermission: Option B strict confidentiality — raises 404 Not Found for unauthorized callers.
"""

from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission

from .access import is_club_system_admin
from .authorization import access_context_for
from .models import MemberRoleType, OrgUnitType, RoleScope

is_system_admin = is_club_system_admin


class IsClubSystemAdmin(BasePermission):
    """Grants access strictly to Club System Administrators (never bare is_staff or tech-team-only admins)."""

    message = _("You must be a club system administrator to perform this action.")

    def has_permission(self, request, view):
        return is_club_system_admin(request.user)


# Alias preserving Project B's class name while enforcing the hardened Club System Admin check.
IsSystemAdmin = IsClubSystemAdmin


class RankingStealthPermission(BasePermission):
    """Option B strict confidentiality gate: raises generic 404 Not Found for anyone except
    Superusers, Group 6E Ranking Governance roles, Team Leads (4A), and Assigned Team Managers (4B)."""

    def has_permission(self, request, view):
        ctx = access_context_for(request)
        if not ctx.can_access_ranking:
            raise NotFound(_("Not found."))
        return True


def _has_active_head_role(member, scopes: tuple[str, ...]) -> bool:
    if not member or not member.is_authenticated:
        return False
    qs = member.memberships.filter(
        role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
        role__scope__in=scopes,
        end_date__isnull=True,
        org_unit__is_active=True,
    )
    if scopes == (RoleScope.TECHNICAL,):
        qs = qs.filter(org_unit__type=OrgUnitType.TECHNICAL_DEPARTMENT, org_unit__is_team_board=False)
    elif scopes == (RoleScope.CLUB,):
        qs = qs.filter(org_unit__type__in=(OrgUnitType.CLUB_DEPARTMENT, OrgUnitType.CLUB_POLE))
    return qs.exists()


class IsDepartmentHeadClub(BasePermission):
    message = _("You must be a Club department head to perform this action.")

    def has_permission(self, request, view):
        return _has_active_head_role(request.user, (RoleScope.CLUB,))


class IsDepartmentHeadTechnical(BasePermission):
    message = _("You must be a technical department head to perform this action.")

    def has_permission(self, request, view):
        return _has_active_head_role(request.user, (RoleScope.TECHNICAL,))


class IsDepartmentHead(BasePermission):
    message = _("You must be a department head to perform this action.")

    def has_permission(self, request, view):
        return _has_active_head_role(
            request.user,
            (RoleScope.CLUB, RoleScope.TECHNICAL),
        )
