"""
Dual-lane live synchronization of the 7 predefined Django auth.Groups and Executive Bureau seating.

Operational Lane (mutually exclusive highest-tier wins):
  Admins > Department Heads > Project Managers > Members

Ranking Lane (independent, additive — never elevates operational privileges):
  Ranking Admins, Ranking Config Admins, Ranking Publish Admins
"""
from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Iterable

from django.contrib.auth.models import Group, Permission
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from ..models import MemberRoleType, OrgUnitType

logger = logging.getLogger("members.auth")


# ---------- Predefined Django Permission Groups (7 Fixed Groups) ----------
# Operational (4): Admins, Department Heads, Project Managers, Members
# Ranking (3): Ranking Admins, Ranking Config Admins, Ranking Publish Admins

GROUP_PERMISSIONS: dict[str, list[str] | None] = {
    "Admins": None,  # None = every permission
    "Department Heads": [
        "members.view_member",
        "members.change_member",
        "members.view_membership",
        "members.add_membership",
        "members.change_membership",
        "members.view_orgunit",
        "members.view_role",
        "members.view_alumniprofile",
        # task_management perms for Department Heads
        "task_management.view_workorder",
        "task_management.change_workorder",
        "task_management.view_deliverable",
        "task_management.change_deliverable",
        "task_management.view_submission",
        "task_management.view_review",
        "task_management.add_review",
        # subsystems perms for Department Heads
        "subsystems.view_subsystem",
        "subsystems.add_subsystem",
        "subsystems.change_subsystem",
        "subsystems.delete_subsystem",
        "subsystems.view_lifecyclestep",
        "subsystems.view_subsystemstepprogress",
        "subsystems.change_subsystemstepprogress",
        "subsystems.view_membersubsystem",
        "subsystems.add_membersubsystem",
        "subsystems.change_membersubsystem",
    ],
    "Project Managers": [
        "members.view_member",
        "members.view_membership",
        "members.view_orgunit",
        "members.view_role",
        # projects perms for Project Managers (strictly scoped at API layer to own project)
        "projects.view_project",
        "projects.change_project",
        "projects.view_projectmember",
        "projects.add_projectmember",
        "projects.change_projectmember",
        "projects.delete_projectmember",
        # read-only operational visibility across task_management & subsystems
        "task_management.view_season",
        "task_management.view_projectdepartment",
        "task_management.view_workorder",
        "task_management.view_deliverable",
        "task_management.view_submission",
        "task_management.view_review",
        "subsystems.view_subsystem",
        "subsystems.view_lifecyclestep",
        "subsystems.view_subsystemstepprogress",
        "subsystems.view_membersubsystem",
    ],
    "Members": [
        "members.view_member",
        "members.view_membership",
        "members.view_orgunit",
        "members.view_role",
        # task_management perms for regular Members
        "task_management.view_workorder",
        "task_management.view_deliverable",
        "task_management.add_submission",
        "task_management.view_submission",
        "task_management.change_milestone",
        "task_management.add_milestone",
        # subsystems perms for regular Members
        "subsystems.view_subsystem",
        "subsystems.view_lifecyclestep",
        "subsystems.view_subsystemstepprogress",
        "subsystems.change_subsystemstepprogress",
        "subsystems.view_membersubsystem",
    ],
    # Ranking groups — synced in an independent additive lane so assigning a ranking
    # group never overwrites or elevates a member's operational group.
    "Ranking Admins": [
        "task_management.view_scoresnapshot",
        "task_management.view_qualityinput",
        "task_management.view_calculationrun",
        "task_management.view_rankingauditlog",
    ],
    "Ranking Config Admins": [
        "task_management.add_formulaversion",
        "task_management.change_formulaversion",
    ],
    "Ranking Publish Admins": [
        "task_management.add_calculationrun",
    ],
}

OPERATIONAL_GROUP_PRIORITY: tuple[str, ...] = (
    "Admins",
    "Department Heads",
    "Project Managers",
    "Members",
)
OPERATIONAL_GROUPS: frozenset[str] = frozenset(OPERATIONAL_GROUP_PRIORITY)
RANKING_GROUPS: frozenset[str] = frozenset(
    ("Ranking Admins", "Ranking Config Admins", "Ranking Publish Admins")
)
PREDEFINED_PERMISSION_GROUPS: tuple[str, ...] = (
    *OPERATIONAL_GROUP_PRIORITY,
    "Ranking Admins",
    "Ranking Config Admins",
    "Ranking Publish Admins",
)
# Decision 3 (2026-12-24): ONLY System Administrators (`Admins`) receive `is_staff=True`.
# All other groups (Department Heads, Team Board, Treasurer, Project Managers, Members, Ranking) get `is_staff=False`.
STAFF_GROUPS: frozenset[str] = frozenset(("Admins",))

ROLE_TYPE_TO_GROUP: dict[str, str] = {
    MemberRoleType.ADMIN: "Admins",
    MemberRoleType.HEAD_OF_DEPARTMENT: "Department Heads",
    MemberRoleType.MEMBER: "Members",
}

RANKING_CODE_TO_GROUP: dict[str, str] = {
    "ranking-admin": "Ranking Admins",
    "ranking-config-admin": "Ranking Config Admins",
    "ranking-publish-admin": "Ranking Publish Admins",
}


class GroupSyncService:
    """
    Dual-lane live synchronization of Django auth.Groups for ERP members.

    Lane 1 — Operational (`Admins` > `Department Heads` > `Project Managers` > `Members`):
      - Strictly enforces Club vs Technical-Team Admin separation (`SEC-03` + decision D-025):
        only governing club memberships (`board`, `team-manager`, `information-systems-lead`,
        or explicit global-root/board `Admins`-group roles) grant the global `Admins` group.
      - Technical-team admin roles (e.g. `chief-engineer`, `rov-team-lead`) and `treasurer`
        never receive the global `Admins` group (they receive `Department Heads` for staff
        scope and are authorized per-subtree via `is_technical_team_admin`).
      - Auto-synced `executive-bureau-member` is ignored in the operational lane so leaders
        land accurately in `Department Heads`.
      - Works for ALL members (including API-created members with `code=None`).

    Lane 2 — Ranking (`Ranking Admins`, `Ranking Config Admins`, `Ranking Publish Admins`):
      - Managed additively and independently from operational groups so assigning or
        revoking a ranking role never alters a member's operational group or `is_staff`.
    """

    @classmethod
    def sync_group_permissions(cls) -> tuple[dict[str, Group], list[tuple[str, bool, int, list[str]]]]:
        """
        Ensure all 7 predefined auth.Groups exist with their canonical Django permissions.
        Returns `(groups_by_name, report_entries)` where each entry is
        `(group_name, created, perm_count, missing_codenames)`.
        """
        groups: dict[str, Group] = {}
        report: list[tuple[str, bool, int, list[str]]] = []

        for name, codenames in GROUP_PERMISSIONS.items():
            group, created = Group.objects.get_or_create(name=name)
            groups[name] = group
            missing: list[str] = []

            if codenames is None:
                perms = Permission.objects.all()
            else:
                q = Q()
                for c in codenames:
                    parts = c.split(".", 1)
                    if len(parts) == 2:
                        q |= Q(content_type__app_label=parts[0], codename=parts[1])
                    else:
                        q |= Q(codename=c)
                perms = Permission.objects.filter(q) if codenames else Permission.objects.none()
                found = {
                    f"{p.content_type.app_label}.{p.codename}"
                    for p in perms.select_related("content_type")
                }
                missing = [c for c in codenames if "." in c and c not in found]

            group.permissions.set(perms)
            report.append((name, created, perms.count(), missing))

        return groups, report

    @classmethod
    def _ensure_predefined_groups(cls, names: Iterable[str] | None = None) -> dict[str, Group]:
        target_names = tuple(names) if names is not None else PREDEFINED_PERMISSION_GROUPS
        existing = {
            g.name: g
            for g in Group.objects.filter(name__in=target_names)
        }
        for name in target_names:
            if name not in existing:
                existing[name], _ = Group.objects.get_or_create(name=name)
        return existing

    @classmethod
    def _role_has_permission_group_field(cls) -> bool:
        from ..models import Role

        return any(f.name == "permission_group" for f in Role._meta.concrete_fields)

    @classmethod
    def _grants_club_admins_group(cls, membership, perm_group_name: str | None) -> bool:
        """
        True iff this active membership grants the club-wide `Admins` Django Group
        (Decision 1 + SEC-03 + SEC-C05):
          - Uses `role_capabilities()` (`RoleCapability.SYSTEM_ADMIN`) and Board ADMIN check.
          - Strictly EXCLUDES `team-manager`, `treasurer`, `executive-bureau-member`, and ranking roles.
        """
        from ..authorization import is_ranking_role, role_capabilities
        from ..models import RoleCapability

        if not membership.org_unit.is_active or is_ranking_role(membership.role):
            return False
        caps = role_capabilities(membership.role, membership.org_unit)
        return RoleCapability.SYSTEM_ADMIN in caps

    @classmethod
    def _compute_lanes_for_members(
        cls, member_ids: list[int]
    ) -> tuple[dict[int, str], dict[int, set[str]]]:
        """Compute `(operational_by_member, ranking_by_member)` in O(1) queries."""
        from ..access import BUREAU_MEMBER_ROLE
        from ..models import Membership

        if not member_ids:
            return {}, {}

        has_perm_group = cls._role_has_permission_group_field()
        m_qs = Membership.objects.filter(
            member_id__in=member_ids,
            end_date__isnull=True,
            org_unit__is_active=True,
        )
        if has_perm_group:
            m_qs = m_qs.select_related("role", "role__permission_group", "org_unit")
        else:
            m_qs = m_qs.select_related("role", "org_unit")

        priority_idx = {name: idx for idx, name in enumerate(OPERATIONAL_GROUP_PRIORITY)}
        best_operational: dict[int, str] = {}
        ranking_sets: dict[int, set[str]] = defaultdict(set)

        def _consider_operational(mid: int, group_name: str) -> None:
            if group_name not in priority_idx:
                return
            current = best_operational.get(mid)
            if current is None or priority_idx[group_name] < priority_idx[current]:
                best_operational[mid] = group_name

        for m in m_qs:
            role = m.role
            role_code = role.code or ""

            # Lane 2 — Ranking (additive, never elevates operational tier)
            if role_code in RANKING_CODE_TO_GROUP:
                ranking_sets[m.member_id].add(RANKING_CODE_TO_GROUP[role_code])

            perm_group_name = None
            if has_perm_group and getattr(role, "permission_group_id", None):
                perm_group_name = role.permission_group.name
                if perm_group_name in RANKING_GROUPS:
                    ranking_sets[m.member_id].add(perm_group_name)

            # Lane 1 — Operational: strictly ignore auto-synced executive-bureau-member
            if role_code == BUREAU_MEMBER_ROLE:
                continue

            if cls._grants_club_admins_group(m, perm_group_name):
                _consider_operational(m.member_id, "Admins")
            elif perm_group_name == "Admins" or role.role_type == MemberRoleType.ADMIN:
                # Non-governing ADMIN roles (technical-team admins like chief-engineer / rov-lead,
                # treasurer, or a moved board-member role) get Department Heads staff scope, never global Admins.
                _consider_operational(m.member_id, "Department Heads")
            elif perm_group_name in OPERATIONAL_GROUPS:
                _consider_operational(m.member_id, perm_group_name)
            else:
                _consider_operational(
                    m.member_id,
                    ROLE_TYPE_TO_GROUP.get(role.role_type, "Members"),
                )

        # Include active open Project Manager roles (NEVER elevate Ranking or Department Heads via ProjectMember.role_ref — SEC-C01!)
        try:
            from apps.projects.models import Project, ProjectMember, ProjectStatus

            open_statuses = [
                ProjectStatus.PLANNED,
                ProjectStatus.ACTIVE,
                ProjectStatus.ON_HOLD,
            ]
            active_pm_ids = set(
                Project.objects.filter(
                    project_manager_id__in=member_ids,
                    status__in=open_statuses,
                ).values_list("project_manager_id", flat=True)
            )
            for mid in active_pm_ids:
                _consider_operational(mid, "Project Managers")

            pm_fields = {f.name for f in ProjectMember._meta.concrete_fields}
            if "is_project_manager" in pm_fields:
                pm_qs = ProjectMember.objects.filter(
                    member_id__in=member_ids,
                    is_active=True,
                    end_date__isnull=True,
                    is_project_manager=True,
                    project__status__in=open_statuses,
                ).values_list("member_id", flat=True)
                for mid in pm_qs:
                    _consider_operational(mid, "Project Managers")
        except Exception:
            # projects app tables may not exist in early migration states
            pass

        operational_map = {mid: best_operational.get(mid, "Members") for mid in member_ids}
        ranking_map = {mid: ranking_sets.get(mid, set()) for mid in member_ids}
        return operational_map, ranking_map

    @classmethod
    def sync_members(
        cls,
        member_ids: Iterable[int],
        *,
        sync_staff: bool = True,
        groups: dict[str, Group] | None = None,
    ) -> list[tuple[int, str, list[str]]]:
        """
        Synchronize operational + ranking Django Groups (and optionally `is_staff`)
        for the given member IDs. Returns `(member_id, op_group, ranking_groups)` for
        members whose group assignments actually changed. Superusers are never demoted.
        """
        from ..models import Member

        ids = sorted({int(mid) for mid in member_ids if mid is not None})
        if not ids:
            return []

        members = list(Member.objects.filter(pk__in=ids).prefetch_related("groups"))
        if not members:
            return []

        operational_map, ranking_map = cls._compute_lanes_for_members([m.pk for m in members])

        needed_group_names = set(operational_map.values())
        for rset in ranking_map.values():
            needed_group_names.update(rset)

        if groups is None:
            groups = cls._ensure_predefined_groups(needed_group_names)
        else:
            missing_names = needed_group_names - set(groups.keys())
            if missing_names:
                groups = {**groups, **cls._ensure_predefined_groups(missing_names)}

        changes: list[tuple[int, str, list[str]]] = []
        promote_staff_ids: list[int] = []
        demote_staff_ids: list[int] = []

        for member in members:
            if member.is_superuser:
                continue

            wanted_op_name = operational_map[member.pk]
            wanted_rk_names = ranking_map[member.pk]

            current_groups = list(member.groups.all())
            current_op_groups = [g for g in current_groups if g.name in OPERATIONAL_GROUPS]
            current_rk_groups = [g for g in current_groups if g.name in RANKING_GROUPS]

            current_op_names = {g.name for g in current_op_groups}
            current_rk_names = {g.name for g in current_rk_groups}

            changed = False

            if current_op_names != {wanted_op_name}:
                to_remove = [g for g in current_op_groups if g.name != wanted_op_name]
                if to_remove:
                    member.groups.remove(*to_remove)
                if wanted_op_name not in current_op_names:
                    member.groups.add(groups[wanted_op_name])
                changed = True

            if current_rk_names != wanted_rk_names:
                rk_to_remove = [g for g in current_rk_groups if g.name not in wanted_rk_names]
                if rk_to_remove:
                    member.groups.remove(*rk_to_remove)
                rk_to_add = [groups[name] for name in (wanted_rk_names - current_rk_names)]
                if rk_to_add:
                    member.groups.add(*rk_to_add)
                changed = True

            if changed:
                changes.append((member.pk, wanted_op_name, sorted(wanted_rk_names)))

            if sync_staff:
                should_be_staff = wanted_op_name in STAFF_GROUPS
                if should_be_staff and not member.is_staff:
                    promote_staff_ids.append(member.pk)
                elif not should_be_staff and member.is_staff:
                    demote_staff_ids.append(member.pk)

        if promote_staff_ids:
            Member.objects.filter(pk__in=promote_staff_ids, is_staff=False).update(is_staff=True)
        if demote_staff_ids:
            Member.objects.filter(
                pk__in=demote_staff_ids, is_staff=True, is_superuser=False
            ).update(is_staff=False)

        return changes

    @classmethod
    def sync_member(
        cls,
        member_id: int,
        *,
        sync_staff: bool = True,
        groups: dict[str, Group] | None = None,
    ) -> list[tuple[int, str, list[str]]]:
        """Synchronize operational + ranking Django Groups for a single member."""
        return cls.sync_members([member_id], sync_staff=sync_staff, groups=groups)

    @classmethod
    def sync_all_members(
        cls,
        *,
        sync_staff: bool = True,
        groups: dict[str, Group] | None = None,
    ) -> list[tuple[int, str, list[str]]]:
        """Synchronize operational + ranking Django Groups for ALL members in the database."""
        from ..models import Member

        all_ids = list(Member.objects.values_list("pk", flat=True))
        return cls.sync_members(all_ids, sync_staff=sync_staff, groups=groups)


def sync_executive_bureau():
    """
    Ensure every member who currently holds a leadership role with `grants_executive_bureau=True`
    also has an active "Executive Bureau Member" membership in the Executive Bureau org unit.
    Members who no longer hold such a role have their Bureau membership ended on today's
    Algiers local date (not deleted — history is kept).
    """
    from ..models import Membership, OrgUnit, Role

    bureau = OrgUnit.objects.filter(code="executive-bureau").first()
    bureau_role = Role.objects.filter(code="executive-bureau-member").first()

    if bureau is None or bureau_role is None:
        return

    with transaction.atomic():
        leaders = set(
            Membership.objects.filter(
                end_date__isnull=True,
                role__grants_executive_bureau=True,
            )
            .exclude(org_unit=bureau)
            .values_list("member_id", flat=True)
        )

        existing = {
            m.member_id: m
            for m in Membership.objects.filter(
                org_unit=bureau,
                role=bureau_role,
                end_date__isnull=True,
            )
        }

        for member_id in leaders - existing.keys():
            Membership.objects.create(
                member_id=member_id,
                org_unit=bureau,
                role=bureau_role,
                is_primary=False,
            )
            logger.info("Bureau membership created for member_id=%s", member_id)

        to_end = existing.keys() - leaders
        if to_end:
            Membership.objects.filter(
                org_unit=bureau,
                role=bureau_role,
                end_date__isnull=True,
                member_id__in=to_end,
            ).update(end_date=timezone.localdate())
            for mid in to_end:
                logger.info("Bureau membership ended for member_id=%s", mid)


def sync_admins_group(membership):
    """Backward-compatible entry point delegating to GroupSyncService."""
    GroupSyncService.sync_member(membership.member_id, sync_staff=True)


def revoke_all_user_sessions(member) -> None:
    """
    Immediately revoke every active JWT refresh token, invalidate all issued access tokens
    (by incrementing `member.token_version`), and clear active Django sessions for `member`
    (SEC-H01 immediate revocation guarantee).
    """
    from django.db.models import F

    from ..models import Member

    Member.objects.filter(pk=member.pk).update(token_version=F("token_version") + 1)
    try:
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

        outstanding = OutstandingToken.objects.filter(user_id=member.pk)
        for token in outstanding:
            BlacklistedToken.objects.get_or_create(token=token)
    except Exception:
        pass
    try:
        from django.contrib.sessions.models import Session

        for sess in Session.objects.filter(expire_date__gte=timezone.now()):
            try:
                data = sess.get_decoded()
            except Exception:
                continue
            if str(data.get("_auth_user_id")) == str(member.pk):
                sess.delete()
    except Exception:
        pass


def revoke_rights(member):
    """
    An excluded or soft-closed member (all memberships ended): remove from all 7 predefined
    Django groups, clear user_permissions & `is_staff`, and immediately revoke all JWTs & sessions.
    Superusers are left untouched.
    """
    from ..models import Member

    if member.is_superuser:
        return
    member.groups.remove(*Group.objects.filter(name__in=PREDEFINED_PERMISSION_GROUPS))
    member.user_permissions.clear()
    Member.objects.filter(pk=member.pk).update(is_staff=False)
    revoke_all_user_sessions(member)
