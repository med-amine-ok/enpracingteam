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

from .models import (
    TECHNICAL_DEPT_TYPES,
    TECHNICAL_TEAM_TYPES,
    MemberRoleType,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleScope,
)

ADMINS_GROUP = "Admins"
DEPARTMENT_HEADS_GROUP = "Department Heads"
CONTACT_FIELDS = ("phone", "facebook_url")
RANKING_ROLE_CODES: frozenset[str] = frozenset(
    {"ranking-admin", "ranking-config-admin", "ranking-publish-admin"}
)
RANKING_GROUP_NAMES: frozenset[str] = frozenset(
    {"Ranking Admins", "Ranking Config Admins", "Ranking Publish Admins"}
)

# Codes of the governing units and of the Team Manager's role (seed_org_units, seed_roles).
BOARD_UNIT = "board"
BUREAU_UNIT = "executive-bureau"
TEAM_MANAGER_ROLE = "team-manager"
# The Information Systems Lead runs the ERP: a club admin too (decided with the user, 2026-12).
INFORMATION_SYSTEMS_LEAD_ROLE = "information-systems-lead"
# The roles that make a club admin wherever they are held (besides the Board's memberships).
ADMIN_ROLES = (TEAM_MANAGER_ROLE, INFORMATION_SYSTEMS_LEAD_ROLE)
# The positions in the club, by unit (decision D-025): the roles a member holds in the Board or the Bureau. Not
# "Executive Bureau Member": every leader holds it, kept up to date by services.sync_executive_bureau.
POSITIONS = {
    BOARD_UNIT: ("president", "vice-president", "board-member"),
    BUREAU_UNIT: ("treasurer",),
}


def governing(prefix=""):
    """The active memberships (behind `prefix`, e.g. "memberships__") that give the club admin's rights: in the
    Board of Directors, or as Team Manager (decision D-025) or Information Systems Lead."""
    return Q(**{f"{prefix}end_date__isnull": True}) & (
        Q(**{f"{prefix}org_unit__code": BOARD_UNIT}) | Q(**{f"{prefix}role__code__in": ADMIN_ROLES})
    )


# The membership every leader gets in the Executive Bureau (services.sync_executive_bureau): not a position.
BUREAU_MEMBER_ROLE = "executive-bureau-member"


def bureau_positions(prefix=""):
    """The active memberships (behind `prefix`) of a position given in the Executive Bureau, such as the Treasurer:
    not the membership every leader gets there (decision D-025). They see the whole team's dashboard and ranking."""
    return Q(**{f"{prefix}end_date__isnull": True, f"{prefix}org_unit__code": BUREAU_UNIT}) & ~Q(
        **{f"{prefix}role__code": BUREAU_MEMBER_ROLE}
    )


def club_admins_filter():
    """The members who are club admins, as a filter on Member (with .distinct())."""
    return Q(is_superuser=True) | Q(groups__name=ADMINS_GROUP) | governing("memberships__")


def is_club_admin(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser or user.groups.filter(name=ADMINS_GROUP).exists():
        return True
    return Membership.objects.filter(governing(), member=user).exists()


# Canonical alias used across consolidated RBAC permissions (strictly separates Club vs Technical-Team Admins).
is_club_system_admin = is_club_admin


def technical_team_admin_unit_ids(user) -> set[int]:
    """IDs of technical team root OrgUnits (`fs_team` / `technical_team`) where `user` holds an explicit active
    ADMIN role directly on the team or on a child team board / technical department (e.g. `fs-team-board`),
    excluding auto-synced `executive-bureau-member`."""
    if not getattr(user, "is_authenticated", False):
        return set()
    rows = (
        Membership.objects.filter(
            member=user,
            end_date__isnull=True,
        )
        .filter(
            Q(org_unit__type__in=TECHNICAL_TEAM_TYPES)
            | Q(
                org_unit__type__in=(OrgUnitType.GOVERNING_BODY, *TECHNICAL_DEPT_TYPES),
                org_unit__parent__type__in=TECHNICAL_TEAM_TYPES,
            )
        )
        .filter(
            Q(role__role_type=MemberRoleType.ADMIN) | Q(role__permission_group__name=ADMINS_GROUP)
        )
        .exclude(role__code=BUREAU_MEMBER_ROLE)
        .values_list("org_unit_id", "org_unit__type", "org_unit__parent_id")
    )
    team_ids: set[int] = set()
    for uid, utype, pid in rows:
        if utype in TECHNICAL_TEAM_TYPES:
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
    if team is None:
        return False
    return team.pk in technical_team_admin_unit_ids(user)


def is_technical_team_admin_for_org(user, org_unit_id: int | None) -> bool:
    """Convenience wrapper accepting an OrgUnit primary key."""
    if not org_unit_id:
        return False
    unit = OrgUnit.objects.filter(pk=org_unit_id).first()
    return is_technical_team_admin(user, unit)


def has_ranking_role(user) -> bool:
    """True if `user` is a superuser or holds any active confidential Ranking role."""
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    return (
        Membership.objects.filter(member=user, end_date__isnull=True)
        .filter(
            Q(role__code__in=RANKING_ROLE_CODES)
            | Q(role__permission_group__name__in=RANKING_GROUP_NAMES)
        )
        .exists()
    )


def is_ranking_role(role: Role | None) -> bool:
    """True if `role` is a confidential ranking role (by code or permission group)."""
    if role is None:
        return False
    if (role.code or "") in RANKING_ROLE_CODES:
        return True
    if role.permission_group_id and role.permission_group is not None:
        return role.permission_group.name in RANKING_GROUP_NAMES
    return False


def headed_unit_ids(user):
    """Ids of the org units this user currently heads (active head-of-department memberships)."""
    if not getattr(user, "is_authenticated", False):
        return set()
    return set(
        Membership.objects.filter(
            member=user, end_date__isnull=True, role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT
        ).values_list("org_unit_id", flat=True)
    )


class ContactAccess:
    """Per-request answer to "may this viewer see that member's contact details?".

    Computes the viewer's admin status and headed units once, then answers for each member
    from their (ideally prefetched) memberships, so a list of N members costs no extra queries.
    """

    def __init__(self, viewer):
        self.viewer = viewer
        self.is_admin = is_club_admin(viewer)
        self.headed_units = headed_unit_ids(viewer) if not self.is_admin else set()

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
    """Primary role scope of a unit: FS_TEAM for Formula Student units (including Team Board),
    TECHNICAL_PROJECT for other technical teams/departments (e.g. MATE ROV), CLUB otherwise."""
    if unit.type in (OrgUnitType.FS_TEAM, OrgUnitType.FS_DEPARTMENT):
        return RoleScope.FS_TEAM
    if unit.type in (OrgUnitType.TECHNICAL_TEAM, OrgUnitType.TECHNICAL_DEPARTMENT):
        return RoleScope.TECHNICAL_PROJECT
    if unit.type == OrgUnitType.GOVERNING_BODY and unit.parent_id is not None:
        owning_team = unit.owning_technical_team()
        if owning_team is not None:
            if owning_team.type == OrgUnitType.FS_TEAM:
                return RoleScope.FS_TEAM
            return RoleScope.TECHNICAL_PROJECT
    return RoleScope.CLUB


def allowed_scopes_for(unit) -> set[str]:
    """Role scopes accepted for memberships in `unit`. Technical teams/departments accept both
    `technical_project` roles and generic `club` roles (e.g. Member / Project Manager)."""
    if unit.type in (OrgUnitType.FS_TEAM, OrgUnitType.FS_DEPARTMENT):
        return {RoleScope.FS_TEAM}
    if unit.type in (OrgUnitType.TECHNICAL_TEAM, OrgUnitType.TECHNICAL_DEPARTMENT):
        return {RoleScope.TECHNICAL_PROJECT, RoleScope.CLUB}
    if unit.type == OrgUnitType.GOVERNING_BODY and unit.parent_id is not None:
        owning_team = unit.owning_technical_team()
        if owning_team is not None:
            if owning_team.type == OrgUnitType.FS_TEAM:
                return {RoleScope.FS_TEAM}
            return {RoleScope.TECHNICAL_PROJECT, RoleScope.CLUB}
    return {RoleScope.CLUB}


class MemberAdding:
    """Where this viewer may add members from the web app, and with which roles (decision D-024)."""

    def __init__(self, viewer):
        self.viewer = viewer
        self.is_admin = is_club_admin(viewer)
        active = OrgUnit.objects.filter(is_active=True)
        if self.is_admin:
            self.unit_ids = set(active.values_list("pk", flat=True))
        else:
            below = set()
            for unit in OrgUnit.objects.filter(pk__in=headed_unit_ids(viewer)):
                below.update(unit.descendant_ids())
            self.unit_ids = set(active.filter(pk__in=below).values_list("pk", flat=True))

    @property
    def can_add(self):
        return bool(self.unit_ids)

    def can_edit(self, member):
        """May change this member from the web app: a superuser anyone; a non-superuser club admin anyone except a
        superuser (preventing e-mail takeover); a department head the regular members of the units they head (and
        below), never another leader or club admin."""
        if member.is_superuser and not getattr(self.viewer, "is_superuser", False):
            return False
        if self.is_admin:
            return True
        if not self.unit_ids or is_club_admin(member):
            return False
        current = list(member.memberships.filter(end_date__isnull=True).select_related("role"))
        if any(m.role.is_leadership for m in current):
            return False
        return any(m.org_unit_id in self.unit_ids for m in current)

    def can_end(self, membership):
        """May end this membership: a club admin any; a head a non-leadership one in the units they may add to."""
        if self.is_admin:
            return True
        return membership.org_unit_id in self.unit_ids and not membership.role.is_leadership

    def roles(self):
        roles = Role.objects.select_related("permission_group").order_by("scope", "-is_leadership", "name")
        if self.is_admin:
            return roles
        return roles.filter(is_leadership=False).exclude(
            Q(code__in=RANKING_ROLE_CODES) | Q(permission_group__name__in=RANKING_GROUP_NAMES)
        )

    def positions(self):
        """The positions in the club the viewer may give, as (unit, role): the club admins only (decision D-025)."""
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
        """The projects under way or planned the viewer may put the member in: any for a club admin; for a head,
        those of the units they may add to and of the units above them (an FS department's lead, the FS team's)."""
        from apps.projects.models import Project, ProjectStatus  # the projects app builds on this one

        projects = Project.objects.filter(status__in=(ProjectStatus.PLANNED, ProjectStatus.ACTIVE)).order_by("name")
        if self.is_admin:
            return projects
        units = set(self.unit_ids)
        for unit in OrgUnit.objects.filter(pk__in=self.unit_ids).select_related("parent"):
            while unit.parent_id is not None:
                unit = unit.parent
                units.add(unit.pk)
        return projects.filter(org_unit_id__in=units)


def contact_access_for(request):
    """ContactAccess cached on the request object (one per request)."""
    access = getattr(request, "_contact_access", None)
    if access is None:
        access = ContactAccess(getattr(request, "user", None))
        request._contact_access = access
    return access
