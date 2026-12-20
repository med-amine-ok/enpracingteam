"""
Custom DRF permissions for ENP Racing Team unified RBAC.

Strict separation of Club System Admins vs Technical-Team Subtree Admins (SEC-03):
  - IsClubSystemAdmin / IsSystemAdmin: Django superuser, Admins group, Board of Directors,
    Team Manager, or Information Systems Lead. NEVER granted by auto-synced
    `executive-bureau-member`, `treasurer`, or technical-team-scoped roles (`rov-team-lead`).
  - IsDepartmentHeadFS / IsDepartmentHeadClub / IsDepartmentHeadTechnical / IsDepartmentHead:
    active `head_of_department` role in the corresponding scope.
"""

from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import BasePermission

from .access import is_club_system_admin
from .models import TECHNICAL_ROLE_SCOPES, MemberRoleType, RoleScope

is_system_admin = is_club_system_admin


class IsClubSystemAdmin(BasePermission):
    """Grants access strictly to Club System Administrators (never bare is_staff or tech-team-only admins)."""

    message = _("You must be a club system administrator to perform this action.")

    def has_permission(self, request, view):
        return is_club_system_admin(request.user)


# Alias preserving Project B's class name while enforcing the hardened Club System Admin check.
IsSystemAdmin = IsClubSystemAdmin


def _has_active_head_role(member, scopes: tuple[str, ...]) -> bool:
    if not member or not member.is_authenticated:
        return False
    return member.memberships.filter(
        role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
        role__scope__in=scopes,
        end_date__isnull=True,
    ).exists()


class IsDepartmentHeadFS(BasePermission):
    message = _("You must be a Formula Student department head to perform this action.")

    def has_permission(self, request, view):
        return _has_active_head_role(request.user, (RoleScope.FS_TEAM,))


class IsDepartmentHeadClub(BasePermission):
    message = _("You must be a Club department head to perform this action.")

    def has_permission(self, request, view):
        return _has_active_head_role(request.user, (RoleScope.CLUB,))


class IsDepartmentHeadTechnical(BasePermission):
    message = _("You must be a technical department head to perform this action.")

    def has_permission(self, request, view):
        return _has_active_head_role(request.user, tuple(TECHNICAL_ROLE_SCOPES))


class IsDepartmentHead(BasePermission):
    message = _("You must be a department head to perform this action.")

    def has_permission(self, request, view):
        return _has_active_head_role(
            request.user,
            (RoleScope.FS_TEAM, RoleScope.CLUB, RoleScope.TECHNICAL_PROJECT),
        )
