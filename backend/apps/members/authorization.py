"""
Centralized, request-scoped RBAC & Authorization Engine for ENP Racing Team ERP.

Single source of truth for:
  - 5-Level Organizational Scopes: System / Club / Technical Team / Department / Project-Subsystem-Self
  - Dynamic DB-backed capabilities (`Role.capabilities`, `OrgUnit.is_team_board`)
  - Strict separation of Club System Admins vs Technical Team Board Admins (Decision 1: `team-manager` is Group 4B, NEVER System Admin)
  - Option B Strict Club-Wide Ranking & Scoring Confidentiality (`404 Not Found` stealth for everyone except
    System Superusers, Group 6E Ranking Governance roles, Team Leads [4A], and Assigned Team Managers [4B])
  - `is_staff = True` ONLY for System Administrators (Decision 3)
  - Scope-partitioned multi-membership composition, account status enforcement, and Separation of Duties (SoD).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from django.db.models import Q
from django.utils.translation import gettext as _
from rest_framework.exceptions import NotFound, PermissionDenied

from .models import (
    EmailTopic,
    MemberRoleType,
    MemberStatus,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleCapability,
    RoleScope,
)

ADMINS_GROUP = "Admins"
DEPARTMENT_HEADS_GROUP = "Department Heads"
PROJECT_MANAGERS_GROUP = "Project Managers"
MEMBERS_GROUP = "Members"

RANKING_ROLE_CODES: frozenset[str] = frozenset(
    {"ranking-admin", "ranking-config-admin", "ranking-publish-admin"}
)
RANKING_GROUP_NAMES: frozenset[str] = frozenset(
    {"Ranking Admins", "Ranking Config Admins", "Ranking Publish Admins"}
)

BOARD_UNIT = "board"
BUREAU_UNIT = "executive-bureau"
BUREAU_MEMBER_ROLE = "executive-bureau-member"
INFORMATION_SYSTEMS_LEAD_ROLE = "information-systems-lead"
TEAM_MANAGER_ROLE = "team-manager"

# Canonical fallback capability mapping for minimal test fixtures that construct seeded role codes
# directly via `Role.objects.create(code=...)` without populating `capabilities`.
# Explicitly EXCLUDES `team-manager` from `system.admin` (Decision 1) and EXCLUDES `chief-engineer`
# and `manufacturing-workshop-lead` from any `ranking.*` capability (Option B Stealth).
_LEGACY_CODE_CAPABILITIES: dict[str, frozenset[str]] = {
    "board-member": frozenset({RoleCapability.SYSTEM_ADMIN, RoleCapability.GOVERNANCE_BUREAU_POSITION}),
    "president": frozenset({RoleCapability.SYSTEM_ADMIN, RoleCapability.GOVERNANCE_BUREAU_POSITION}),
    "vice-president": frozenset({RoleCapability.SYSTEM_ADMIN, RoleCapability.GOVERNANCE_BUREAU_POSITION}),
    "information-systems-lead": frozenset({RoleCapability.SYSTEM_ADMIN}),
    "treasurer": frozenset({
        RoleCapability.FINANCE_MANAGE_ACCOUNTING,
        RoleCapability.FINANCE_VIEW_ALL,
        RoleCapability.GOVERNANCE_BUREAU_POSITION,
        RoleCapability.ASSISTANT_MANAGE_SOURCES,
    }),
    "operations-lead": frozenset({
        RoleCapability.PROCUREMENT_APPROVE_OPERATIONS,
        RoleCapability.PROCUREMENT_FULFILL,
        RoleCapability.SPONSORSHIP_MANAGE,
        RoleCapability.INVENTORY_MANAGE,
        RoleCapability.EQUIPMENT_MANAGE,
    }),
    "logistics-coordinator": frozenset({
        RoleCapability.PROCUREMENT_FULFILL,
        RoleCapability.INVENTORY_MANAGE,
        RoleCapability.EQUIPMENT_MANAGE,
        RoleCapability.SPONSORSHIP_MANAGE,
    }),
    "team-lead": frozenset({RoleCapability.RANKING_TEAM_ACCESS}),
    "team-manager": frozenset({
        RoleCapability.RANKING_TEAM_ACCESS,
        RoleCapability.RANKING_TEAM_PUBLISH,
        RoleCapability.MEETINGS_DECIDE_EXCUSES,
    }),
    "manufacturing-workshop-lead": frozenset({
        RoleCapability.EQUIPMENT_CERTIFY,
        RoleCapability.EQUIPMENT_MANAGE,
        RoleCapability.INVENTORY_MANAGE,
    }),
}


def is_ranking_role(role: Role | None) -> bool:
    """True iff `role` is one of the 3 confidential Lane-2 Ranking Governance roles."""
    if role is None:
        return False
    if (role.code or "") in RANKING_ROLE_CODES:
        return True
    if role.permission_group_id and role.permission_group is not None:
        return role.permission_group.name in RANKING_GROUP_NAMES
    return False


def role_capabilities(role: Role | None, org_unit: OrgUnit | None = None) -> frozenset[str]:
    """Resolve effective capability codes for a `(role, org_unit)` pair without hardcoding IDs.

    Priority:
      1. Explicit DB-stored `role.capabilities` (always authoritative when populated).
      2. Structural Board rule: `role_type == ADMIN` on `board` governing body (excluding
         ranking roles, `executive-bureau-member`, and `treasurer`).
      3. Canonical code fallback for minimal unit-test fixtures that instantiate seeded role
         codes directly without running `seed_roles` (strictly respecting Decision 1 & Option B).
    """
    if role is None:
        return frozenset()
    code = role.code or ""
    if code == BUREAU_MEMBER_ROLE or is_ranking_role(role):
        return frozenset()

    raw_caps = set(role.capabilities or ())
    if not raw_caps and code in _LEGACY_CODE_CAPABILITIES:
        raw_caps.update(_LEGACY_CODE_CAPABILITIES[code])

    # Structural governing Board rule (SEC-C05 hardened: requires role_type == ADMIN, never MEMBER or ranking).
    if (
        org_unit is not None
        and (org_unit.code or "") == BOARD_UNIT
        and role.role_type == MemberRoleType.ADMIN
        and code != "treasurer"
    ):
        raw_caps.add(RoleCapability.SYSTEM_ADMIN)
        raw_caps.add(RoleCapability.GOVERNANCE_BUREAU_POSITION)

    # Explicit non-synced Executive Bureau officer seat (never auto-synced `executive-bureau-member`,
    # never `treasurer`): grants governance bureau oversight & assistant source management, NOT `system.admin`.
    if (
        org_unit is not None
        and (org_unit.code or "") == "executive-bureau"
        and role.role_type == MemberRoleType.ADMIN
        and code not in (BUREAU_MEMBER_ROLE, "treasurer")
    ):
        raw_caps.add(RoleCapability.GOVERNANCE_BUREAU_POSITION)
        raw_caps.add(RoleCapability.ASSISTANT_MANAGE_SOURCES)
        raw_caps.add(RoleCapability.FINANCE_VIEW_ALL)

    # Explicit root-level Club Admin role placed on ROOT with Admins group.
    if (
        org_unit is not None
        and org_unit.type == OrgUnitType.ROOT
        and role.role_type == MemberRoleType.ADMIN
        and role.permission_group_id
        and role.permission_group is not None
        and role.permission_group.name == ADMINS_GROUP
    ):
        raw_caps.add(RoleCapability.SYSTEM_ADMIN)

    # Decision 1 safeguard: `team-manager` NEVER implicitly carries `system.admin`.
    if code == TEAM_MANAGER_ROLE:
        raw_caps.discard(RoleCapability.SYSTEM_ADMIN)

    # Structural scope check: any ADMIN-typed or GLOBAL-scoped `system.admin` role (e.g. board-member,
    # president) ONLY confers `system.admin` when held on a GOVERNING_BODY or ROOT unit (moving a board
    # membership to a regular department immediately revokes Club System Admin rights).
    # Note: `information-systems-lead` has role_type=HEAD_OF_DEPARTMENT on dept-information-systems, so it is preserved.
    if (
        RoleCapability.SYSTEM_ADMIN in raw_caps
        and org_unit is not None
        and (
            getattr(role, "default_scope_level", None) == "global"
            or role.role_type == MemberRoleType.ADMIN
        )
        and org_unit.type not in (OrgUnitType.GOVERNING_BODY, OrgUnitType.ROOT)
    ):
        raw_caps.discard(RoleCapability.SYSTEM_ADMIN)

    return frozenset(raw_caps)


def is_team_board_unit(unit: OrgUnit | None) -> bool:
    """True if `unit` is a technical team's Team Board org unit (dynamic `is_team_board` flag,
    or legacy governing_body child directly under a `TECHNICAL_TEAM`)."""
    if unit is None:
        return False
    if getattr(unit, "is_team_board", False):
        return True
    if unit.parent_id is not None and unit.parent is not None and unit.parent.type == OrgUnitType.TECHNICAL_TEAM:
        if unit.type == OrgUnitType.GOVERNING_BODY:
            return True
    return False


def membership_team_root(membership: Membership) -> OrgUnit | None:
    """If `membership` confers Technical Team Board administration on a technical team, return that
    `TECHNICAL_TEAM` root OrgUnit; otherwise return None."""
    role = membership.role
    if (role.code or "") == BUREAU_MEMBER_ROLE or is_ranking_role(role):
        return None
    is_admin_role = role.role_type == MemberRoleType.ADMIN or (
        role.permission_group_id
        and role.permission_group is not None
        and role.permission_group.name == ADMINS_GROUP
    )

    unit = membership.org_unit
    if not unit.is_active:
        return None
    caps = role_capabilities(role, unit)
    has_team_board_cap = bool(
        caps
        & {
            RoleCapability.RANKING_TEAM_ACCESS,
            RoleCapability.RANKING_TEAM_PUBLISH,
            RoleCapability.MEETINGS_DECIDE_EXCUSES,
        }
    )
    if unit.type == OrgUnitType.TECHNICAL_TEAM:
        if is_admin_role or role.role_type == MemberRoleType.HEAD_OF_DEPARTMENT or has_team_board_cap:
            return unit
        return None
    if (
        unit.parent_id is not None
        and unit.parent is not None
        and unit.parent.is_active
        and unit.parent.type == OrgUnitType.TECHNICAL_TEAM
    ):
        if is_team_board_unit(unit) and (is_admin_role or role.is_leadership or has_team_board_cap):
            return unit.parent
        if unit.type == OrgUnitType.TECHNICAL_DEPARTMENT and is_admin_role:
            return unit.parent
    return None


@dataclass(frozen=True)
class RankingGovernanceFlags:
    is_admin: bool = False
    is_config_admin: bool = False
    is_publish_admin: bool = False

    @property
    def any(self) -> bool:
        return self.is_admin or self.is_config_admin or self.is_publish_admin


class AccessContext:
    """
    Per-request centralized authorization context for an authenticated `Member`.

    Loads active memberships, org tree topology, open managed/joined projects, and active
    subsystem assignments once in O(1) queries, then answers every permission, scope,
    capability, SoD, and Option B stealth query consistently across all 20 Django apps.
    """

    def __init__(self, user):
        self.user = user
        self.is_authenticated: bool = bool(getattr(user, "is_authenticated", False))
        self.is_active_account: bool = bool(self.is_authenticated and getattr(user, "is_active", False))
        self.status: str = getattr(user, "status", "") if self.is_authenticated else ""
        self.is_alumni: bool = self.is_authenticated and self.status == MemberStatus.ALUMNI
        self.is_on_leave: bool = self.is_authenticated and self.status == MemberStatus.ON_LEAVE
        self.is_operational: bool = self.is_active_account and self.status == MemberStatus.ACTIVE
        self.is_superuser: bool = bool(self.is_authenticated and getattr(user, "is_superuser", False))

        self.active_memberships: list[Membership] = []
        self.is_system_admin: bool = self.is_superuser
        self.capabilities: set[str] = set()
        self.capability_team_roots: dict[str, set[int]] = defaultdict(set)

        # Scope unit ID sets (strictly active OrgUnits, excluding `executive-bureau-member`)
        self.direct_unit_ids: set[int] = set()
        self.club_headed_direct_ids: set[int] = set()
        self.club_headed_unit_ids: set[int] = set()  # Own Club Dept + child Poles ONLY (stops before TECHNICAL_TEAM!)
        self.tech_headed_direct_ids: set[int] = set()
        self.tech_headed_unit_ids: set[int] = set()  # Own TECHNICAL_DEPARTMENT (is_team_board=False) + child sub-units ONLY
        self.team_admin_root_ids: set[int] = set()  # Root TECHNICAL_TEAM IDs where user is Team Board Admin
        self.team_admin_unit_ids: set[int] = set()  # Full subtrees of `team_admin_root_ids`

        # Ranking governance (Lane 2) & Team-scoped ranking (Group 4A Team Lead / 4B Team Manager)
        self.ranking_governance = RankingGovernanceFlags(
            is_admin=self.is_superuser,
            is_config_admin=self.is_superuser,
            is_publish_admin=self.is_superuser,
        )
        self.ranking_team_root_ids: set[int] = set()
        self.ranking_team_unit_ids: set[int] = set()
        self.ranking_publish_team_root_ids: set[int] = set()
        self.ranking_publish_team_unit_ids: set[int] = set()

        # Lazy caches
        self._org_tree: dict[int, tuple[int | None, str, bool, bool]] | None = None
        self._children_by_parent: dict[int | None, list[int]] | None = None
        self._managed_project_ids: set[int] | None = None
        self._direct_managed_project_ids: set[int] | None = None
        self._involved_project_ids: set[int] | None = None
        self._assigned_subsystem_ids: set[int] | None = None

        if self.is_authenticated:
            self._load()

    def _load_org_tree(self) -> None:
        if self._org_tree is not None:
            return
        self._org_tree = {}
        self._children_by_parent = defaultdict(list)
        for uid, pid, utype, is_active, is_board in OrgUnit.objects.values_list(
            "id", "parent_id", "type", "is_active", "is_team_board"
        ):
            self._org_tree[uid] = (pid, utype, is_active, is_board)
            self._children_by_parent[pid].append(uid)

    def subtree_ids(self, root_id: int, *, stop_at_technical_team: bool = False, active_only: bool = True) -> set[int]:
        self._load_org_tree()
        assert self._org_tree is not None and self._children_by_parent is not None
        if root_id not in self._org_tree:
            return set()
        result: set[int] = {root_id}
        frontier = [root_id]
        while frontier:
            nxt: list[int] = []
            for uid in frontier:
                for cid in self._children_by_parent.get(uid, ()):
                    if cid in result:
                        continue
                    _pid, utype, is_active, _is_board = self._org_tree[cid]
                    if active_only and not is_active:
                        continue
                    if stop_at_technical_team and utype == OrgUnitType.TECHNICAL_TEAM:
                        continue
                    result.add(cid)
                    nxt.append(cid)
            frontier = nxt
        return result

    def owning_technical_team_id(self, unit_id: int | None) -> int | None:
        if not unit_id:
            return None
        self._load_org_tree()
        assert self._org_tree is not None
        seen: set[int] = set()
        cur: int | None = unit_id
        while cur is not None and cur not in seen and cur in self._org_tree:
            seen.add(cur)
            pid, utype, _is_active, _is_board = self._org_tree[cur]
            if utype == OrgUnitType.TECHNICAL_TEAM:
                return cur
            cur = pid
        return None

    def _load(self) -> None:
        # Check Django Groups (Admins + Lane-2 Ranking groups)
        group_names = set(self.user.groups.values_list("name", flat=True))
        if ADMINS_GROUP in group_names:
            self.is_system_admin = True

        rk_admin = self.is_superuser or ("Ranking Admins" in group_names)
        rk_config = self.is_superuser or ("Ranking Config Admins" in group_names)
        rk_publish = self.is_superuser or ("Ranking Publish Admins" in group_names)

        # Load active memberships on active OrgUnits
        memberships = list(
            Membership.objects.filter(
                member=self.user,
                end_date__isnull=True,
                org_unit__is_active=True,
            ).select_related("role", "role__permission_group", "org_unit", "org_unit__parent")
        )
        self.active_memberships = memberships

        for m in memberships:
            role = m.role
            unit = m.org_unit
            rcode = role.code or ""
            pg_name = (
                role.permission_group.name
                if role.permission_group_id and role.permission_group is not None
                else None
            )

            # Lane 2: Confidential Ranking Governance roles (independent, never grants operational rights)
            if rcode == "ranking-admin" or pg_name == "Ranking Admins":
                rk_admin = True
                continue
            if rcode == "ranking-config-admin" or pg_name == "Ranking Config Admins":
                rk_config = True
                continue
            if rcode == "ranking-publish-admin" or pg_name == "Ranking Publish Admins":
                rk_publish = True
                continue

            # Auto-synced executive-bureau-member is strictly informational (SEC-C03 fix).
            if rcode == BUREAU_MEMBER_ROLE:
                continue

            self.direct_unit_ids.add(unit.pk)
            caps = role_capabilities(role, unit)
            self.capabilities.update(caps)

            if RoleCapability.SYSTEM_ADMIN in caps:
                self.is_system_admin = True

            # Team Board / Technical Team Admin resolution (SEC-C12 fix: ascends fs-team-board -> fs-team)
            team_root = membership_team_root(m)
            if team_root is not None:
                self.team_admin_root_ids.add(team_root.pk)
                for cap in caps:
                    self.capability_team_roots[cap].add(team_root.pk)
                if RoleCapability.RANKING_TEAM_ACCESS in caps:
                    self.ranking_team_root_ids.add(team_root.pk)
                if RoleCapability.RANKING_TEAM_PUBLISH in caps:
                    self.ranking_publish_team_root_ids.add(team_root.pk)
                    self.ranking_team_root_ids.add(team_root.pk)

            # Department Heads (strictly role_type == HEAD_OF_DEPARTMENT, separated by Club vs Technical)
            if role.role_type == MemberRoleType.HEAD_OF_DEPARTMENT:
                if role.scope == RoleScope.CLUB and unit.type in (
                    OrgUnitType.CLUB_DEPARTMENT,
                    OrgUnitType.CLUB_POLE,
                ):
                    self.club_headed_direct_ids.add(unit.pk)
                elif (
                    role.scope == RoleScope.TECHNICAL
                    and unit.type == OrgUnitType.TECHNICAL_DEPARTMENT
                    and not is_team_board_unit(unit)
                ):
                    self.tech_headed_direct_ids.add(unit.pk)

        self.ranking_governance = RankingGovernanceFlags(
            is_admin=rk_admin,
            is_config_admin=rk_config,
            is_publish_admin=rk_publish,
        )

        # Expand scopes using in-memory org tree
        for cid in self.club_headed_direct_ids:
            self.club_headed_unit_ids.update(self.subtree_ids(cid, stop_at_technical_team=True))

        for tid in self.tech_headed_direct_ids:
            self.tech_headed_unit_ids.update(self.subtree_ids(tid, stop_at_technical_team=True))

        for tid in self.team_admin_root_ids:
            self.team_admin_unit_ids.update(self.subtree_ids(tid, stop_at_technical_team=False))

        for tid in self.ranking_team_root_ids:
            self.ranking_team_unit_ids.update(self.subtree_ids(tid, stop_at_technical_team=False))

        for tid in self.ranking_publish_team_root_ids:
            self.ranking_publish_team_unit_ids.update(self.subtree_ids(tid, stop_at_technical_team=False))

    # ---------- High-Level Group & Scope Predicates ----------

    def has_capability(self, cap: str) -> bool:
        return self.is_system_admin or (cap in self.capabilities)

    def has_explicit_capability(self, cap: str) -> bool:
        """True only if user explicitly holds `cap` on a role (not implied by System Admin)."""
        return cap in self.capabilities

    @property
    def is_club_department_head(self) -> bool:
        return bool(self.club_headed_direct_ids)

    @property
    def is_technical_department_head(self) -> bool:
        return bool(self.tech_headed_unit_ids)

    @property
    def is_department_head(self) -> bool:
        return self.is_club_department_head or self.is_technical_department_head

    @property
    def is_explicit_bureau_officer(self) -> bool:
        """True ONLY for explicit Executive Bureau officer positions (never auto-synced
        `executive-bureau-member`, never `treasurer`, never `team-manager`)."""
        return self.has_explicit_capability(RoleCapability.GOVERNANCE_BUREAU_POSITION)

    @property
    def is_team_board_member(self) -> bool:
        return bool(self.team_admin_root_ids)

    @property
    def operational_led_unit_ids(self) -> set[int]:
        """All OrgUnit IDs this user leads/administers operationally (Club Dept + Poles,
        Technical Dept, and Full Technical Team Subtrees for Team Board), excluding `executive-bureau`."""
        return self.club_headed_unit_ids | self.tech_headed_unit_ids | self.team_admin_unit_ids

    @property
    def headed_department_ids(self) -> set[int]:
        """Direct department IDs headed via HEAD_OF_DEPARTMENT (Club + Technical)."""
        return self.club_headed_direct_ids | self.tech_headed_unit_ids

    def administers_technical_team(self, unit_or_id: OrgUnit | int | None) -> bool:
        if not self.is_authenticated or unit_or_id is None:
            return False
        if self.is_system_admin:
            return True
        uid = unit_or_id.pk if isinstance(unit_or_id, OrgUnit) else int(unit_or_id)
        team_id = self.owning_technical_team_id(uid)
        return team_id is not None and team_id in self.team_admin_root_ids

    def leads_unit(self, unit_id: int | None) -> bool:
        if not self.is_authenticated or unit_id is None:
            return False
        if self.is_system_admin:
            return True
        return unit_id in self.operational_led_unit_ids

    # ---------- Option B: Strict Club-Wide Ranking & Scoring Stealth Predicates ----------

    @property
    def has_global_ranking_access(self) -> bool:
        """Superuser or Group 6E Ranking Governance role (Ranking Admins / Config / Publish)."""
        return self.is_superuser or self.ranking_governance.any

    @property
    def has_team_ranking_access(self) -> bool:
        """Group 4A (Team Lead) or Group 4B (Assigned Team Manager) with `ranking.team_access`."""
        return bool(self.ranking_team_root_ids)

    @property
    def can_access_ranking(self) -> bool:
        """
        Option B Strict Club-Wide Confidentiality:
        ONLY Superusers, Group 6E Ranking Governance roles, Team Leads (4A), and Assigned Team
        Managers (4B) may access or discover ANY ranking or scoring surface.
        Regular Members, Club/Technical Department Heads, Other Team Board Members (4C),
        Treasurer, Operations, and non-Superuser Club Admins without Ranking roles are ALL
        under 404 stealth!
        """
        return self.has_global_ranking_access or self.has_team_ranking_access

    @property
    def can_access_monthly_ranking(self) -> bool:
        """Who may access `/api/ranking/*` and `/api/contributions/*` (Option B)."""
        return self.is_superuser or self.ranking_governance.is_admin or self.has_team_ranking_access

    @property
    def can_publish_monthly_ranking(self) -> bool:
        """Who may publish monthly ranking runs (Superuser, Ranking Publish Admin, or Team Manager 4B)."""
        return (
            self.is_superuser
            or self.ranking_governance.is_publish_admin
            or bool(self.ranking_publish_team_root_ids)
        )

    @property
    def can_access_quality_inputs(self) -> bool:
        """Under Option B: ONLY Superuser, Ranking Admins (6E), Team Leads (4A), and Team Managers (4B)."""
        return self.is_superuser or self.ranking_governance.is_admin or self.has_team_ranking_access

    def can_enter_quality_for_department(self, department_id: int | None) -> bool:
        if not self.can_access_quality_inputs:
            return False
        if self.is_superuser or self.ranking_governance.is_admin:
            return True
        return department_id is not None and department_id in self.ranking_team_unit_ids

    def can_mark_quality_on_validation(self, department_id: int | None) -> bool:
        """Who may give the 0-5 quality mark while validating a Deliverable: those who manage the marks, and the Head
        of that very department. The Head's mark is blind: written once with the validation, never read back, and it
        opens no scoring surface (still 404). Neither the Team Board (4C) nor a bare Club Admin has this right."""
        if self.can_enter_quality_for_department(department_id):
            return True
        return department_id is not None and department_id in (self.club_headed_unit_ids | self.tech_headed_unit_ids)

    @property
    def is_ranking_stealth_denied(self) -> bool:
        """True for everyone NOT authorized under Option B — triggers 404 stealth and field stripping."""
        return not self.can_access_ranking

    def available_email_topics(self) -> list[str]:
        """Email topics visible to this member (strips `EmailTopic.RANKING` unless `can_access_ranking`)."""
        topics = [choice[0] for choice in EmailTopic.choices]
        if not self.can_access_ranking:
            topics = [t for t in topics if t != EmailTopic.RANKING]
        return topics

    # ---------- Lazy Project & Subsystem Loading ----------

    def _load_projects(self) -> None:
        if self._managed_project_ids is not None:
            return
        from apps.projects.models import Project, ProjectMember, ProjectStatus

        open_statuses = (ProjectStatus.PLANNED, ProjectStatus.ACTIVE, ProjectStatus.ON_HOLD)
        direct_pm = set(
            Project.objects.filter(
                project_manager=self.user, status__in=open_statuses
            ).values_list("pk", flat=True)
        )
        pm_rows = set(
            ProjectMember.objects.filter(
                member=self.user,
                is_active=True,
                end_date__isnull=True,
                is_project_manager=True,
                project__status__in=open_statuses,
            ).values_list("project_id", flat=True)
        )
        direct = direct_pm | pm_rows
        self._direct_managed_project_ids = direct
        # Program PM rolls down to direct open child Parts
        if direct:
            child_parts = set(
                Project.objects.filter(
                    parent_project_id__in=direct, status__in=open_statuses
                ).values_list("pk", flat=True)
            )
            self._managed_project_ids = direct | child_parts
        else:
            self._managed_project_ids = set()

        member_projects = set(
            ProjectMember.objects.filter(
                member=self.user,
                is_active=True,
                end_date__isnull=True,
                project__status__in=open_statuses,
            ).values_list("project_id", flat=True)
        )
        self._involved_project_ids = self._managed_project_ids | member_projects

    @property
    def managed_project_ids(self) -> set[int]:
        self._load_projects()
        assert self._managed_project_ids is not None
        return self._managed_project_ids

    @property
    def direct_managed_project_ids(self) -> set[int]:
        self._load_projects()
        assert self._direct_managed_project_ids is not None
        return self._direct_managed_project_ids

    @property
    def involved_project_ids(self) -> set[int]:
        self._load_projects()
        assert self._involved_project_ids is not None
        return self._involved_project_ids

    @property
    def assigned_subsystem_ids(self) -> set[int]:
        if self._assigned_subsystem_ids is None:
            from apps.subsystems.models import MemberSubsystem

            self._assigned_subsystem_ids = set(
                MemberSubsystem.objects.filter(
                    member=self.user, end_date__isnull=True
                ).values_list("subsystem_id", flat=True)
            )
        return self._assigned_subsystem_ids

    # ---------- Specialized Domain Capability Checks ----------

    @property
    def can_manage_finance_accounting(self) -> bool:
        return self.has_capability(RoleCapability.FINANCE_MANAGE_ACCOUNTING)

    @property
    def can_view_all_finances(self) -> bool:
        return self.can_manage_finance_accounting or self.has_capability(RoleCapability.FINANCE_VIEW_ALL)

    @property
    def can_approve_operations_purchases(self) -> bool:
        return self.has_capability(RoleCapability.PROCUREMENT_APPROVE_OPERATIONS)

    @property
    def can_fulfill_purchases(self) -> bool:
        return self.has_capability(RoleCapability.PROCUREMENT_FULFILL)

    @property
    def can_manage_sponsorships(self) -> bool:
        return self.has_capability(RoleCapability.SPONSORSHIP_MANAGE)

    @property
    def can_manage_inventory(self) -> bool:
        return self.has_capability(RoleCapability.INVENTORY_MANAGE)

    @property
    def can_manage_equipment(self) -> bool:
        return self.has_capability(RoleCapability.EQUIPMENT_MANAGE)

    @property
    def can_certify_equipment(self) -> bool:
        return self.has_capability(RoleCapability.EQUIPMENT_CERTIFY)

    @property
    def can_manage_assistant_sources(self) -> bool:
        return self.has_capability(RoleCapability.ASSISTANT_MANAGE_SOURCES)

    @property
    def can_decide_club_excuses(self) -> bool:
        return self.is_system_admin

    @property
    def excuse_decision_team_unit_ids(self) -> set[int]:
        """Technical team unit IDs where user holds `meetings.decide_excuses` (e.g. Team Manager 4B)."""
        unit_ids: set[int] = set()
        for tid in self.capability_team_roots.get(RoleCapability.MEETINGS_DECIDE_EXCUSES, ()):
            unit_ids.update(self.subtree_ids(tid, stop_at_technical_team=False))
        return unit_ids

    # ---------- Separation of Duties (SoD) & Stealth Helpers ----------

    def require_not_self(self, target_member_id: int | None, message: str | None = None) -> None:
        if target_member_id is not None and self.user.pk == target_member_id:
            raise PermissionDenied(message or _("You cannot approve or perform this action on yourself."))

    def require_ranking_stealth(self, allowed: bool) -> None:
        """Raise generic 404 Not Found when unauthorized on a ranking/scoring surface (Option B stealth)."""
        if not allowed:
            raise NotFound(_("Not found."))


def access_context_for(request_or_user) -> AccessContext:
    """Return a cached `AccessContext` per HTTP request, or build one directly for a `Member`."""
    if hasattr(request_or_user, "user"):
        ctx = getattr(request_or_user, "_access_context", None)
        if ctx is None:
            ctx = AccessContext(getattr(request_or_user, "user", None))
            request_or_user._access_context = ctx
        return ctx
    return AccessContext(request_or_user)
