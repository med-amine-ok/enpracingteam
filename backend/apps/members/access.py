# apps/members/access.py
"""
Who may see or manage which members. Single place for these rules, used by the API
serializers and the Django admin, so they can be changed in one spot.

- Club admins see and manage everyone: the superusers, the "Admins" group, and (decision D-025) whoever governs,
  that is every active member of the Board of Directors, the Team Manager and the Information Systems Lead (who runs
  the ERP). The Executive Bureau, which every leader joins (services.sync_executive_bureau), does not: the Admins group follows the governing roles.
- A department head sees and manages the members of the units they currently head.
- Personal contact details (phone, Facebook) are visible to the member themselves,
  club admins, and the heads of a unit the member currently belongs to.
- Editing a member from the web app: club admins anyone; a department head the regular (non-leadership) members
  of the units they head and those below them: their identity (not their e-mail), status, projects within their
  reach, and memberships with a non-leadership role in those units (testers' feedback, 2026-12).
- Adding a member from the web app (decision D-024): club admins, to any active unit with any role;
  a department head, to the units they head and those below them, with a role that is not a
  leadership one (a head never makes another head). Only the club admins give a position in the club (the Board's
  or the Executive Bureau's roles) and put the new member in projects anywhere; a head, in the projects of the
  units they may add to (decision D-025).
"""

from django.db.models import Q

from .authorization import (
    ADMINS_GROUP,
    BOARD_UNIT,
    BUREAU_MEMBER_ROLE,
    BUREAU_UNIT,
    DEPARTMENT_HEADS_GROUP,
    INFORMATION_SYSTEMS_LEAD_ROLE,
    RANKING_GROUP_NAMES,
    RANKING_ROLE_CODES,
    TEAM_MANAGER_ROLE,
    AccessContext,
    access_context_for,
    is_ranking_role,
    is_team_board_unit,
    role_capabilities,
)
from .models import (
    MemberRoleType,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleCapability,
    RoleScope,
)

CONTACT_FIELDS = ("phone", "facebook_url")

# Decision 1 (2026-12-24): `team-manager` is strictly a Technical Team Board role (Group 4B),
# NEVER an implicit Club System Administrator. Only Board ADMIN roles, IS Lead, and explicit
# `RoleCapability.SYSTEM_ADMIN` roles confer Club System Admin rights.
ADMIN_ROLES = (INFORMATION_SYSTEMS_LEAD_ROLE,)
POSITIONS = {
    BOARD_UNIT: ("president", "vice-president", "board-member"),
    BUREAU_UNIT: ("treasurer",),
}


def governing(prefix=""):
    """Active memberships (behind `prefix`, e.g. 'memberships__') that confer Club System Admin rights:
    - Active membership on an active unit with `RoleCapability.SYSTEM_ADMIN` (excluding ranking/bureau-member), OR
    - Active `role_type=ADMIN` membership in the Board of Directors (SEC-C05: never MEMBER/ranking/treasurer), OR
    - Active Information Systems Lead membership.
    Never matches `team-manager` (Decision 1) or `executive-bureau-member` (SEC-C03)."""
    return (
        Q(**{f"{prefix}end_date__isnull": True, f"{prefix}org_unit__is_active": True})
        & ~Q(**{f"{prefix}role__code": BUREAU_MEMBER_ROLE})
        & ~Q(**{f"{prefix}role__code": TEAM_MANAGER_ROLE})
        & ~Q(**{f"{prefix}role__code__in": RANKING_ROLE_CODES})
        & ~Q(**{f"{prefix}role__permission_group__name__in": RANKING_GROUP_NAMES})
        & (
            (
                Q(**{f"{prefix}role__capabilities__contains": [RoleCapability.SYSTEM_ADMIN]})
                & (
                    (
                        ~Q(**{f"{prefix}role__default_scope_level": "global"})
                        & ~Q(**{f"{prefix}role__role_type": MemberRoleType.ADMIN})
                    )
                    | Q(**{f"{prefix}org_unit__type__in": (OrgUnitType.GOVERNING_BODY, OrgUnitType.ROOT)})
                )
            )
            | (
                Q(**{f"{prefix}org_unit__code": BOARD_UNIT, f"{prefix}role__role_type": MemberRoleType.ADMIN})
                & ~Q(**{f"{prefix}role__code": "treasurer"})
            )
            | Q(**{f"{prefix}role__code__in": ADMIN_ROLES})
        )
    )


def bureau_positions(prefix=""):
    """Explicit officer positions in the Executive Bureau (e.g. Treasurer), never auto-synced
    `executive-bureau-member`."""
    return (
        Q(
            **{
                f"{prefix}end_date__isnull": True,
                f"{prefix}org_unit__is_active": True,
                f"{prefix}org_unit__code": BUREAU_UNIT,
            }
        )
        & ~Q(**{f"{prefix}role__code": BUREAU_MEMBER_ROLE})
    )


def club_admins_filter():
    """The members who are club admins, as a filter on Member (with .distinct()).
    Uses a subquery on Membership so negated predicates inside `governing()` apply to the
    same Membership row rather than excluding members who also hold an auto-synced
    `executive-bureau-member` membership."""
    return (
        Q(is_superuser=True)
        | Q(groups__name=ADMINS_GROUP)
        | Q(pk__in=Membership.objects.filter(governing()).values("member_id"))
    )


def is_club_admin(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser or user.groups.filter(name=ADMINS_GROUP).exists():
        return True
    return Membership.objects.filter(governing(), member=user).exists()


# Canonical alias used across consolidated RBAC permissions (strictly separates Club vs Technical-Team Admins).
is_club_system_admin = is_club_admin


def technical_team_admin_unit_ids(user) -> set[int]:
    """IDs of active technical team root OrgUnits (`technical_team`) where `user` holds an explicit active
    ADMIN role directly on the team or on a child team board / technical department,
    excluding auto-synced `executive-bureau-member` and ranking roles."""
    if not getattr(user, "is_authenticated", False):
        return set()
    rows = (
        Membership.objects.filter(
            member=user,
            end_date__isnull=True,
            org_unit__is_active=True,
        )
        .filter(
            Q(org_unit__type=OrgUnitType.TECHNICAL_TEAM)
            | Q(
                org_unit__type__in=(OrgUnitType.GOVERNING_BODY, OrgUnitType.TECHNICAL_DEPARTMENT),
                org_unit__parent__type=OrgUnitType.TECHNICAL_TEAM,
                org_unit__parent__is_active=True,
            )
        )
        .filter(
            Q(role__role_type=MemberRoleType.ADMIN) | Q(role__permission_group__name=ADMINS_GROUP)
        )
        .exclude(role__code=BUREAU_MEMBER_ROLE)
        .exclude(role__code__in=RANKING_ROLE_CODES)
        .exclude(role__permission_group__name__in=RANKING_GROUP_NAMES)
        .values_list("org_unit_id", "org_unit__type", "org_unit__parent_id")
    )
    team_ids: set[int] = set()
    for uid, utype, pid in rows:
        if utype == OrgUnitType.TECHNICAL_TEAM:
            team_ids.add(uid)
        elif pid is not None:
            team_ids.add(pid)
    return team_ids


def is_technical_team_admin(user, org_unit: OrgUnit | None) -> bool:
    """True if `user` is a Club System Admin OR holds an active ADMIN role specifically on `org_unit`'s owning
    technical team (`fs-team` vs `rov-team` strict isolation, SEC-03)."""
    if not getattr(user, "is_authenticated", False) or org_unit is None:
        return False
    if is_club_admin(user):
        return True
    team = org_unit.owning_technical_team()
    if team is None or not team.is_active:
        return False
    return team.pk in technical_team_admin_unit_ids(user)


def is_technical_team_admin_for_org(user, org_unit_id: int | None) -> bool:
    """Convenience wrapper accepting an OrgUnit primary key."""
    if not org_unit_id:
        return False
    unit = OrgUnit.objects.filter(pk=org_unit_id, is_active=True).first()
    return is_technical_team_admin(user, unit)


def has_ranking_role(user) -> bool:
    """True if `user` is a superuser or holds any active confidential Lane-2 Ranking Governance role."""
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    if user.groups.filter(name__in=RANKING_GROUP_NAMES).exists():
        return True
    return (
        Membership.objects.filter(member=user, end_date__isnull=True, org_unit__is_active=True)
        .filter(
            Q(role__code__in=RANKING_ROLE_CODES)
            | Q(role__permission_group__name__in=RANKING_GROUP_NAMES)
        )
        .exists()
    )


def headed_unit_ids(user):
    """Ids of active org units this user currently heads (active head-of-department memberships)."""
    if not getattr(user, "is_authenticated", False):
        return set()
    return set(
        Membership.objects.filter(
            member=user,
            end_date__isnull=True,
            org_unit__is_active=True,
            role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
        ).values_list("org_unit_id", flat=True)
    )


class ContactAccess:
    """Per-request answer to "may this viewer see that member's contact details?".

    Allows: self, Club System Admins, Club Dept Heads (own dept + child poles),
    Technical Dept Heads (own tech dept), and Team Board Members (entire own technical team subtree).
    """

    def __init__(self, viewer):
        self.viewer = viewer
        self.ctx = AccessContext(viewer)
        self.is_admin = self.ctx.is_system_admin
        self.headed_units = self.ctx.operational_led_unit_ids if not self.is_admin else set()

    def can_view(self, member):
        if not getattr(self.viewer, "is_authenticated", False):
            return False
        if self.is_admin or self.viewer.pk == member.pk:
            return True
        if not self.headed_units:
            return False
        return any(
            m.end_date is None and m.org_unit_id in self.headed_units
            for m in member.memberships.all()
        )


def scope_of(unit):
    """Primary role scope of a unit: TECHNICAL for any technical team, technical department, or
    governing body nested under a technical team; CLUB otherwise."""
    if unit.type in (OrgUnitType.TECHNICAL_TEAM, OrgUnitType.TECHNICAL_DEPARTMENT):
        return RoleScope.TECHNICAL
    if unit.type == OrgUnitType.GOVERNING_BODY and unit.parent_id is not None:
        if unit.owning_technical_team() is not None:
            return RoleScope.TECHNICAL
    return RoleScope.CLUB


def allowed_scopes_for(unit) -> set[str]:
    """Role scopes accepted for memberships in `unit` (strict 1-to-1 with `scope_of(unit)`)."""
    return {scope_of(unit)}


class MemberAdding:
    """Where this viewer may add/edit members from the web app, and with which roles (decision D-024 + Team Board)."""

    def __init__(self, viewer):
        self.viewer = viewer
        self.ctx = AccessContext(viewer)
        self.is_admin = self.ctx.is_system_admin
        self.is_team_board = self.ctx.is_team_board_member and not self.is_admin
        active = OrgUnit.objects.filter(is_active=True)
        if self.is_admin:
            self.unit_ids = set(active.values_list("pk", flat=True))
        else:
            # Strict scoping:
            # - Club Dept Heads: own dept + child Club Poles ONLY (stops before TECHNICAL_TEAM!)
            # - Technical Dept Heads: own Technical Department ONLY
            # - Team Board Members (4A/4B/4C): entire own TECHNICAL_TEAM subtree ONLY!
            self.unit_ids = set(
                active.filter(pk__in=self.ctx.operational_led_unit_ids).values_list("pk", flat=True)
            )

    @property
    def can_add(self):
        return bool(self.unit_ids)

    def can_edit(self, member):
        """May change this member from the web app:
        - Superuser: anyone.
        - Non-superuser System Admin: anyone except a Superuser (SEC-02).
        - Team Board Member: non-System-Admin members strictly inside their technical team subtree
          (excluding other Team Board admins unless System Admin).
        - Department Head: non-leadership regular members strictly inside their headed dept subtree."""
        if member.is_superuser and not getattr(self.viewer, "is_superuser", False):
            return False
        if self.is_admin:
            return True
        if not self.unit_ids or is_club_admin(member):
            return False
        current = list(member.memberships.filter(end_date__isnull=True, org_unit__is_active=True).select_related("role", "org_unit"))
        if self.is_team_board:
            # Team Board can manage regular members & dept heads inside their own team (not other Team Board admins)
            if any(
                m.role.role_type == MemberRoleType.ADMIN
                and m.role.code != BUREAU_MEMBER_ROLE
                and not is_ranking_role(m.role)
                for m in current
            ):
                return False
            return any(m.org_unit_id in self.ctx.team_admin_unit_ids for m in current)
        if any(m.role.is_leadership for m in current):
            return False
        return any(m.org_unit_id in self.unit_ids for m in current)

    def can_end(self, membership):
        """May end this membership:
        - Never allows non-superusers to end a confidential Ranking membership (SEC-H03).
        - Club System Admin: any non-ranking membership (Superuser: any).
        - Team Board: non-admin, non-ranking memberships strictly inside own technical team subtree.
        - Department Head: non-leadership, non-ranking memberships strictly inside headed units."""
        if is_ranking_role(membership.role):
            return bool(getattr(self.viewer, "is_superuser", False))
        if self.is_admin:
            return True
        if self.is_team_board and membership.org_unit_id in self.ctx.team_admin_unit_ids:
            return membership.role.role_type != MemberRoleType.ADMIN
        return membership.org_unit_id in self.unit_ids and not membership.role.is_leadership

    def roles(self):
        roles = Role.objects.select_related("permission_group").order_by("scope", "-is_leadership", "name")
        if getattr(self.viewer, "is_superuser", False):
            return roles
        # Non-superusers (even Club System Admins) never assign confidential ranking roles via web UI (SEC-C09).
        roles = roles.exclude(
            Q(code__in=RANKING_ROLE_CODES) | Q(permission_group__name__in=RANKING_GROUP_NAMES)
        )
        if self.is_admin:
            return roles
        if self.is_team_board:
            # Team Board may assign non-ADMIN technical roles inside their technical team (members + tech dept heads).
            return roles.filter(scope=RoleScope.TECHNICAL).exclude(role_type=MemberRoleType.ADMIN)
        return roles.filter(is_leadership=False)

    def positions(self):
        """The positions in the club the viewer may give, as (unit, role): System Admins only (decision D-025)."""
        if not self.is_admin:
            return []
        units = {unit.code: unit for unit in OrgUnit.objects.filter(code__in=POSITIONS, is_active=True)}
        codes = [code for unit_codes in POSITIONS.values() for code in unit_codes]
        roles = {role.code: role for role in Role.objects.filter(code__in=codes)}
        return [
            (units[unit], roles[code])
            for unit, unit_codes in POSITIONS.items() if unit in units
            for code in unit_codes if code in roles
        ]

    def projects(self):
        """Open projects the viewer may put a member in:
        - System Admin: any open project.
        - Team Board / Tech Dept Head: projects owned by their owning technical team or headed units
          (STOPS at `TECHNICAL_TEAM` — never climbs to `dept-projet` or `ROOT`!).
        - Club Dept Head: projects owned strictly by `club_headed_unit_ids`."""
        from apps.projects.models import Project, ProjectStatus

        projects = Project.objects.filter(status__in=(ProjectStatus.PLANNED, ProjectStatus.ACTIVE)).order_by("name")
        if self.is_admin:
            return projects
        units = set(self.unit_ids)
        # Technical dept heads may also place engineers into their own owning TECHNICAL_TEAM's projects
        # (e.g. Electronics Head adding engineer to FS EV/IC projects), stopping strictly at TECHNICAL_TEAM!
        for uid in self.ctx.tech_headed_unit_ids:
            team_id = self.ctx.owning_technical_team_id(uid)
            if team_id is not None:
                units.add(team_id)
        return projects.filter(org_unit_id__in=units)


def contact_access_for(request):
    """ContactAccess cached on the request object (one per request)."""
    access = getattr(request, "_contact_access", None)
    if access is None:
        access = ContactAccess(getattr(request, "user", None))
        request._contact_access = access
    return access
