from __future__ import annotations

from collections import defaultdict

from django.db import IntegrityError, transaction
from django.utils.text import slugify
from django.utils.translation import gettext as _
from rest_framework.exceptions import ValidationError

from apps.members.models import (
    MemberLevel,
    MemberRoleType,
    MemberStatus,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
)

CREATABLE_ORG_UNIT_TYPES: frozenset[str] = frozenset(
    {
        OrgUnitType.CLUB_DEPARTMENT,
        OrgUnitType.CLUB_POLE,
        OrgUnitType.TECHNICAL_TEAM,
        OrgUnitType.TECHNICAL_DEPARTMENT,
    }
)

RESERVED_ORG_UNIT_TYPES: frozenset[str] = frozenset(
    {
        OrgUnitType.ROOT,
        OrgUnitType.GOVERNING_BODY,
    }
)

PROJECT_DEPARTMENT_CODE = "dept-projet"

ALLOWED_PARENT_TYPES: dict[str, frozenset[str]] = {
    OrgUnitType.CLUB_DEPARTMENT: frozenset({OrgUnitType.ROOT}),
    OrgUnitType.CLUB_POLE: frozenset({OrgUnitType.CLUB_DEPARTMENT, OrgUnitType.CLUB_POLE}),
    OrgUnitType.TECHNICAL_TEAM: frozenset({OrgUnitType.CLUB_DEPARTMENT}),
    OrgUnitType.TECHNICAL_DEPARTMENT: frozenset({OrgUnitType.TECHNICAL_TEAM}),
}


class OrgUnitService:
    """
    Domain service managing organizational unit creation, updates, duplicate protection,
    hierarchy/cycle validation, and O(1)-query tree assembly.
    """

    @staticmethod
    def get_project_department() -> OrgUnit | None:
        """Return the canonical active Project Department OrgUnit (`code='dept-projet'`)."""
        return OrgUnit.objects.filter(
            code=PROJECT_DEPARTMENT_CODE, is_active=True
        ).first()

    @staticmethod
    def _generate_unique_code(name: str, explicit_code: str | None = None, *, exclude_pk: int | None = None) -> str:
        if explicit_code is not None:
            raw = explicit_code.strip()
            if not raw:
                raise ValidationError({"code": _("Code cannot be blank when provided.")})
            slug = slugify(raw)
            if not slug:
                raise ValidationError({"code": _("Code must contain alphanumeric characters.")})
            qs = OrgUnit.objects.filter(code=slug)
            if exclude_pk is not None:
                qs = qs.exclude(pk=exclude_pk)
            if qs.exists():
                raise ValidationError({"code": _("An organizational unit with code '%(code)s' already exists.") % {"code": slug}})
            return slug

        base = slugify(name)[:90] or "org-unit"
        candidate = base
        idx = 2
        while OrgUnit.objects.filter(code=candidate).exclude(pk=exclude_pk).exists():
            candidate = f"{base[:85]}-{idx}"
            idx += 1
        return candidate

    @staticmethod
    def _validate_parent_for_type(unit_type: str, parent: OrgUnit | None) -> None:
        allowed = ALLOWED_PARENT_TYPES.get(unit_type)
        if allowed is None:
            return
        if parent is None:
            raise ValidationError(
                {"parent": _("Parent is required when creating or moving a unit of type '%(type)s'.") % {"type": unit_type}}
            )
        if not parent.is_active:
            raise ValidationError({"parent": _("Parent organizational unit must be active.")})
        if parent.type not in allowed:
            allowed_str = ", ".join(sorted(allowed))
            raise ValidationError(
                {
                    "parent": _(
                        "A unit of type '%(type)s' cannot have parent of type '%(parent_type)s' (allowed: %(allowed)s)."
                    )
                    % {"type": unit_type, "parent_type": parent.type, "allowed": allowed_str}
                }
            )
        if unit_type == OrgUnitType.TECHNICAL_TEAM:
            proj_dept = OrgUnitService.get_project_department()
            if proj_dept is not None and parent.pk != proj_dept.pk:
                raise ValidationError(
                    {
                        "parent": _(
                            "Every technical team must have '%(name)s' (%(code)s) as its parent."
                        )
                        % {"name": proj_dept.name, "code": proj_dept.code}
                    }
                )

    @staticmethod
    def _check_duplicate_active_name(name: str, parent: OrgUnit | None, *, exclude_pk: int | None = None) -> None:
        qs = OrgUnit.objects.filter(is_active=True, name__iexact=name)
        if parent is None:
            qs = qs.filter(parent__isnull=True)
        else:
            qs = qs.filter(parent=parent)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            raise ValidationError(
                {
                    "name": _(
                        "An active organizational unit with this name already exists under the same parent."
                    )
                }
            )

    @classmethod
    def create(cls, actor, data: dict) -> OrgUnit:
        payload = dict(data)
        name = (payload.get("name") or "").strip()
        if not name:
            raise ValidationError({"name": _("Name cannot be blank.")})
        payload["name"] = name

        unit_type = payload.get("type")
        if unit_type not in CREATABLE_ORG_UNIT_TYPES:
            raise ValidationError(
                {
                    "type": _(
                        "Cannot create organizational unit of reserved or invalid type '%(type)s'."
                    )
                    % {"type": unit_type}
                }
            )

        parent = payload.get("parent")
        if parent is None and unit_type == OrgUnitType.CLUB_DEPARTMENT:
            parent = OrgUnit.objects.filter(type=OrgUnitType.ROOT, is_active=True).order_by("id").first()
            payload["parent"] = parent
        elif parent is None and unit_type == OrgUnitType.TECHNICAL_TEAM:
            parent = cls.get_project_department()
            payload["parent"] = parent

        cls._validate_parent_for_type(unit_type, parent)

        is_active = payload.get("is_active", True)
        if is_active:
            cls._check_duplicate_active_name(name, parent)

        explicit_code = payload.pop("code", None)
        payload["code"] = cls._generate_unique_code(name, explicit_code)
        payload["is_system_seeded"] = False

        head_member = payload.get("head_member")
        if head_member is not None and not head_member.is_active:
            raise ValidationError({"head_member_id": _("Selected head member account is inactive.")})

        try:
            with transaction.atomic():
                return OrgUnit.objects.create(**payload)
        except IntegrityError as exc:
            raise ValidationError({"name": _("Duplicate organizational unit name or code.")}) from exc

    @classmethod
    def update(cls, actor, instance: OrgUnit, data: dict) -> OrgUnit:
        payload = dict(data)
        errors: dict[str, str] = {}

        if "name" in payload:
            name = (payload["name"] or "").strip()
            if not name:
                errors["name"] = _("Name cannot be blank.")
            else:
                payload["name"] = name
        else:
            name = instance.name

        new_type = payload.get("type", instance.type)
        new_parent = payload.get("parent", instance.parent)
        new_is_active = payload.get("is_active", instance.is_active)

        if instance.type in (OrgUnitType.ROOT, OrgUnitType.GOVERNING_BODY):
            if "type" in payload and new_type != instance.type:
                errors["type"] = _("Cannot change type of system '%(type)s' organizational unit.") % {"type": instance.type}
            if "parent" in payload and (
                (new_parent.pk if new_parent else None) != instance.parent_id
            ):
                errors["parent"] = _("Cannot move system '%(type)s' organizational unit.") % {"type": instance.type}
        elif "type" in payload and new_type != instance.type and new_type in RESERVED_ORG_UNIT_TYPES:
            errors["type"] = _("Cannot change organizational unit to reserved type '%(type)s'.") % {"type": new_type}

        # Cycle detection
        if new_parent is not None:
            if new_parent.pk == instance.pk:
                errors["parent"] = _("An organizational unit cannot be its own parent.")
            elif new_parent.pk in set(instance.descendant_ids()):
                errors["parent"] = _(
                    "Cannot move an organizational unit under one of its own descendants (cycle detected)."
                )

        if errors:
            raise ValidationError(errors)

        if new_type in ALLOWED_PARENT_TYPES and ("parent" in payload or "type" in payload):
            cls._validate_parent_for_type(new_type, new_parent)

        # Deactivation safety guard
        if instance.is_active and new_is_active is False:
            if instance.type in (OrgUnitType.ROOT, OrgUnitType.GOVERNING_BODY):
                raise ValidationError(
                    {"is_active": _("Cannot deactivate system '%(type)s' organizational unit.") % {"type": instance.type}}
                )
            if instance.children.filter(is_active=True).exists():
                raise ValidationError(
                    {"is_active": _("Cannot deactivate an organizational unit that still has active child units.")}
                )
            from apps.projects.models import ProjectStatus

            if instance.projects.filter(
                status__in=[ProjectStatus.PLANNED, ProjectStatus.ACTIVE, ProjectStatus.ON_HOLD]
            ).exists():
                raise ValidationError(
                    {"is_active": _("Cannot deactivate an organizational unit with active or planned projects.")}
                )

        if new_is_active:
            cls._check_duplicate_active_name(name, new_parent, exclude_pk=instance.pk)

        if "code" in payload:
            if instance.is_system_seeded and payload["code"] != instance.code:
                raise ValidationError({"code": _("Cannot change the code of a system-seeded organizational unit.")})
            payload["code"] = cls._generate_unique_code(
                name, payload["code"], exclude_pk=instance.pk
            )

        if "head_member" in payload and payload["head_member"] is not None:
            if not payload["head_member"].is_active:
                raise ValidationError({"head_member_id": _("Selected head member account is inactive.")})

        # Protect is_system_seeded from external mutation
        payload.pop("is_system_seeded", None)

        try:
            with transaction.atomic():
                for field, value in payload.items():
                    setattr(instance, field, value)
                instance.save()
        except IntegrityError as exc:
            raise ValidationError({"name": _("Duplicate organizational unit name or code.")}) from exc

        return instance

    @staticmethod
    def compute_member_count_map(unit_ids: list[int] | None = None) -> dict[int, int]:
        """
        Batch-compute active member count (including all descendant units) for every OrgUnit
        in O(1) SQL queries (2 queries total, zero N+1).
        """
        children_by_parent: dict[int | None, list[int]] = defaultdict(list)
        all_unit_ids: list[int] = []
        for uid, pid in OrgUnit.objects.values_list("id", "parent_id"):
            children_by_parent[pid].append(uid)
            all_unit_ids.append(uid)

        direct_members: dict[int, set[int]] = defaultdict(set)
        for uid, mid in Membership.objects.filter(
            end_date__isnull=True,
            member__is_active=True,
            member__status=MemberStatus.ACTIVE,
        ).values_list("org_unit_id", "member_id"):
            direct_members[uid].add(mid)

        memo: dict[int, set[int]] = {}

        def _collect(uid: int, visiting: set[int]) -> set[int]:
            if uid in memo:
                return memo[uid]
            if uid in visiting:
                return set()
            visiting.add(uid)
            members = set(direct_members.get(uid, set()))
            for cid in children_by_parent.get(uid, ()):
                members |= _collect(cid, visiting)
            visiting.remove(uid)
            memo[uid] = members
            return members

        target_ids = unit_ids if unit_ids is not None else all_unit_ids
        return {uid: len(_collect(uid, set())) for uid in target_ids}

    @classmethod
    def build_tree(cls, units: list[OrgUnit], serializer_cls, *, context: dict | None = None) -> list[dict]:
        """
        Serialize a flat list of OrgUnits into a nested tree with `children[]`, using
        O(1) batch member counts. Units whose parent is not in the filtered list become roots.
        """
        if not units:
            return []

        ctx = dict(context or {})
        if "org_unit_member_counts" not in ctx:
            ctx["org_unit_member_counts"] = cls.compute_member_count_map([u.id for u in units])

        serialized = serializer_cls(units, many=True, context=ctx).data
        node_by_id: dict[int, dict] = {}
        ordered_ids: list[int] = []
        for item in serialized:
            node = dict(item)
            node["children"] = []
            node_by_id[node["id"]] = node
            ordered_ids.append(node["id"])

        roots: list[dict] = []
        for uid in ordered_ids:
            node = node_by_id[uid]
            parent_id = node.get("parent")
            if parent_id is not None and parent_id in node_by_id:
                node_by_id[parent_id]["children"].append(node)
            else:
                roots.append(node)

        return roots

    @classmethod
    def build_directory_filters(cls) -> dict:
        """
        Dynamically compute structured Directory unit filter options from the active OrgUnit
        hierarchy in O(1) SQL queries (zero hardcoded unit codes, names, or IDs):
          - `root`: the top-level organization unit (acts as "All units").
          - `club_departments`: all active `club_department` units (with any non-team child units).
          - `project_teams`: all active technical/project teams (`technical_team`),
            each exposing `has_sub_unit_filter=True` and all of its active direct child units.
        """
        units = list(OrgUnit.objects.filter(is_active=True).order_by("id"))
        counts = cls.compute_member_count_map([u.id for u in units])
        children_by_parent: dict[int | None, list[OrgUnit]] = defaultdict(list)
        for u in units:
            children_by_parent[u.parent_id].append(u)

        def _base(u: OrgUnit) -> dict:
            return {
                "id": u.id,
                "code": u.code,
                "name": u.name,
                "short_name": u.short_name,
                "type": u.type,
                "parent": u.parent_id,
                "member_count": counts.get(u.id, 0),
            }

        root_unit = next((u for u in units if u.type == OrgUnitType.ROOT), None) or next(
            (u for u in units if u.parent_id is None), None
        )

        club_departments = sorted(
            (u for u in units if u.type == OrgUnitType.CLUB_DEPARTMENT),
            key=lambda u: (u.name.lower(), u.id),
        )
        project_teams = sorted(
            (u for u in units if u.type == OrgUnitType.TECHNICAL_TEAM),
            key=lambda u: (u.name.lower(), u.id),
        )

        serialized_departments = []
        for dept in club_departments:
            dept_children = sorted(
                (c for c in children_by_parent.get(dept.id, ()) if c.type != OrgUnitType.TECHNICAL_TEAM),
                key=lambda c: (c.name.lower(), c.id),
            )
            serialized_departments.append(
                {
                    **_base(dept),
                    "has_sub_unit_filter": len(dept_children) > 0,
                    "sub_units": [_base(c) for c in dept_children],
                }
            )

        serialized_teams = []
        for team in project_teams:
            team_children = sorted(
                children_by_parent.get(team.id, ()),
                key=lambda c: (c.name.lower(), c.id),
            )
            serialized_teams.append(
                {
                    **_base(team),
                    "has_sub_unit_filter": True,
                    "sub_units": [_base(c) for c in team_children],
                }
            )

        # Dynamically derive role-type & member-level filter metadata from model enums and Role definitions:
        # any role_type that has non-leadership roles supports the member_level (main / junior) sub-filter.
        non_leadership_role_types = set(
            Role.objects.filter(is_leadership=False).values_list("role_type", flat=True).distinct()
        ) or {MemberRoleType.MEMBER}
        level_options = [{"member_level": lv, "label": str(ll)} for lv, ll in MemberLevel.choices]
        role_types = [
            {
                "role_type": rv,
                "label": str(rl),
                "has_level_filter": rv in non_leadership_role_types,
                "levels": level_options if rv in non_leadership_role_types else [],
            }
            for rv, rl in reversed(MemberRoleType.choices)
        ]

        return {
            "root": _base(root_unit) if root_unit is not None else None,
            "club_departments": serialized_departments,
            "project_teams": serialized_teams,
            "role_types": role_types,
        }

    @classmethod
    def build_project_structure(cls, root_unit: OrgUnit) -> dict:
        """
        Build the project-centric organizational hierarchy for `root_unit` (typically
        Project Department `dept-projet` or a technical team root `fs-team` / `rov-team`)
        in O(1) SQL queries:
          programs (e.g. Formula Student 2026-2027 with EV & IC Parts, or MATE ROV Pioneer 2027
          directly owning its departments/subsystems) -> Project Manager (Team Lead), Team Board,
          Participating Departments & Heads, nested Subsystems -> Main & Junior members +
          unassigned department members.
        """
        from django.utils import timezone

        from apps.members.models import MemberLevel, MemberRoleType
        from apps.projects.health import overdue_count, project_health, project_scope_q, scoped_count_subquery
        from apps.projects.models import Project, ProjectHierarchyRole
        from apps.subsystems.models import MemberSubsystem, Subsystem
        from apps.tasks.models import UNRESOLVED, Task, TaskStatus

        def _unit_ref(u: OrgUnit) -> dict:
            return {"id": u.id, "code": u.code, "name": u.name, "type": u.type}

        def _person(member, role_code: str, role_name: str) -> dict:
            return {
                "id": member.id,
                "first_name": member.first_name,
                "last_name": member.last_name,
                "role_code": role_code,
                "role_name": role_name,
            }

        descendant_ids = root_unit.descendant_ids()
        units = list(
            OrgUnit.objects.filter(id__in=descendant_ids, is_active=True)
            .select_related("parent", "head_member")
            .order_by("id")
        )
        unit_by_id: dict[int, OrgUnit] = {u.id: u for u in units}
        children_by_parent: dict[int | None, list[OrgUnit]] = defaultdict(list)
        for u in units:
            children_by_parent[u.parent_id].append(u)

        from apps.members.access import is_ranking_role

        memberships = [
            ms
            for ms in Membership.objects.filter(
                org_unit_id__in=list(unit_by_id),
                end_date__isnull=True,
                member__is_active=True,
                member__status=MemberStatus.ACTIVE,
            )
            .select_related("member", "role", "role__permission_group", "org_unit")
            .order_by("id")
            if not is_ranking_role(ms.role)
        ]
        memberships_by_unit: dict[int, list[Membership]] = defaultdict(list)
        memberships_by_member: dict[int, list[Membership]] = defaultdict(list)
        for ms in memberships:
            memberships_by_unit[ms.org_unit_id].append(ms)
            memberships_by_member[ms.member_id].append(ms)

        # Department heads directly on root_unit
        dept_heads: list[dict] = []
        seen_root_heads: set[int] = set()
        for ms in memberships_by_unit.get(root_unit.id, []):
            if ms.role.is_leadership and ms.member_id not in seen_root_heads:
                seen_root_heads.add(ms.member_id)
                dept_heads.append(_person(ms.member, ms.role.code or "", ms.role.name))

        # Fetch all projects owned by root_unit or any descendant org unit
        today = timezone.localdate()
        scope = project_scope_q()
        projects = list(
            Project.objects.filter(org_unit_id__in=list(unit_by_id))
            .select_related("org_unit", "parent_project", "project_manager")
            .prefetch_related("departments")
            .annotate(
                tasks_total=scoped_count_subquery(Task.objects.filter(scope)),
                tasks_done=scoped_count_subquery(
                    Task.objects.filter(scope, status=TaskStatus.VALIDATED)
                ),
                tasks_blocked=scoped_count_subquery(
                    Task.objects.filter(scope, blockers__status__in=UNRESOLVED)
                ),
                tasks_overdue=overdue_count(today),
            )
            .order_by("id")
        )
        project_ids = [p.id for p in projects]

        subsystems = list(
            Subsystem.objects.filter(project_id__in=project_ids)
            .select_related("org_unit", "parent_subsystem")
            .order_by("org_unit_id", "id")
        )
        sub_ids = [s.id for s in subsystems]

        assignments = list(
            MemberSubsystem.objects.filter(
                subsystem_id__in=sub_ids,
                end_date__isnull=True,
                member__is_active=True,
                member__status=MemberStatus.ACTIVE,
            )
            .select_related("member")
            .order_by("member__first_name", "member__last_name", "id")
        )
        assignments_by_sub: dict[int, list[MemberSubsystem]] = defaultdict(list)
        assigned_members_by_team_dept: dict[tuple[int, int], set[int]] = defaultdict(set)
        sub_project_unit: dict[int, tuple[int, int | None]] = {}
        project_org_map = {p.id: p.org_unit_id for p in projects}
        for s in subsystems:
            sub_project_unit[s.id] = (project_org_map.get(s.project_id, 0), s.org_unit_id)
        for a in assignments:
            assignments_by_sub[a.subsystem_id].append(a)
            team_uid, dept_uid = sub_project_unit.get(a.subsystem_id, (0, None))
            if dept_uid is not None:
                assigned_members_by_team_dept[(team_uid, dept_uid)].add(a.member_id)

        subs_by_project: dict[int, list[Subsystem]] = defaultdict(list)
        for s in subsystems:
            subs_by_project[s.project_id].append(s)

        def _member_role_on(member_id: int, unit_id: int, fallback_code: str = "", fallback_name: str = "") -> tuple[str, str]:
            for ms in memberships_by_member.get(member_id, []):
                if ms.org_unit_id == unit_id:
                    return (ms.role.code or "", ms.role.name)
            for ms in memberships_by_member.get(member_id, []):
                if ms.role.can_be_project_manager:
                    return (ms.role.code or "", ms.role.name)
            for ms in memberships_by_member.get(member_id, []):
                if ms.is_primary:
                    return (ms.role.code or "", ms.role.name)
            return (fallback_code, fallback_name)

        def _team_board_units(team_unit_id: int) -> list[OrgUnit]:
            return [
                u for u in children_by_parent.get(team_unit_id, [])
                if u.is_team_board
                or u.type == OrgUnitType.GOVERNING_BODY
                or any(
                    ms.role.role_type == MemberRoleType.ADMIN
                    for ms in memberships_by_unit.get(u.id, [])
                )
            ]

        def _team_board_for(team_unit_id: int) -> list[dict]:
            board_units = _team_board_units(team_unit_id)
            # Dynamically order Team Board: Team Lead (can_be_project_manager=True) first,
            # then other executive board leadership roles, then Team Manager / others.
            board_entries: list[tuple[int, int, dict]] = []
            seen: set[int] = set()
            for bu in board_units:
                for ms in memberships_by_unit.get(bu.id, []):
                    if ms.member_id in seen:
                        continue
                    seen.add(ms.member_id)
                    rc = ms.role.code or ""
                    rn = ms.role.name
                    if ms.role.can_be_project_manager:
                        rank = 0
                    elif "manager" in rn.lower() or "manager" in rc.lower():
                        rank = 2
                    else:
                        rank = 1
                    board_entries.append((rank, ms.id, _person(ms.member, rc, rn)))
            board_entries.sort(key=lambda item: (item[0], item[1]))
            return [entry[2] for entry in board_entries]

        def _project_manager_for(proj: Project) -> dict | None:
            if proj.project_manager_id is None or proj.project_manager is None:
                return None
            # Prefer role held on the project's technical team or its child Team Board (so Team Lead resolves directly).
            candidate_unit_ids = [proj.org_unit_id] + [bu.id for bu in _team_board_units(proj.org_unit_id)]
            for cid in candidate_unit_ids:
                for ms in memberships_by_member.get(proj.project_manager_id, []):
                    if ms.org_unit_id == cid:
                        return _person(proj.project_manager, ms.role.code or "", ms.role.name)
            rc, rn = _member_role_on(proj.project_manager_id, proj.org_unit_id, "project-manager", "Project Manager")
            return _person(proj.project_manager, rc, rn)

        def _sub_members(sub_id: int, dept_id: int) -> tuple[list[dict], list[dict]]:
            mains: list[dict] = []
            juniors: list[dict] = []
            for a in assignments_by_sub.get(sub_id, []):
                rc, rn = _member_role_on(a.member_id, dept_id)
                entry = _person(a.member, rc, rn)
                if a.member_level == MemberLevel.JUNIOR:
                    juniors.append(entry)
                else:
                    mains.append(entry)
            return mains, juniors

        def _departments_for(proj: Project) -> list[dict]:
            proj_subs = subs_by_project.get(proj.id, [])
            dept_map: dict[int, OrgUnit] = {}
            for d in proj.departments.all():
                if d.is_active:
                    dept_map[d.id] = unit_by_id.get(d.id, d)
            for s in proj_subs:
                if s.org_unit_id is not None and s.org_unit is not None and s.org_unit.is_active:
                    dept_map[s.org_unit_id] = unit_by_id.get(s.org_unit_id, s.org_unit)

            result: list[dict] = []
            for dept_id in sorted(dept_map):
                dept = dept_map[dept_id]
                dept_ms = memberships_by_unit.get(dept_id, [])
                heads: list[dict] = []
                head_ids: set[int] = set()
                for ms in dept_ms:
                    if ms.role.role_type == MemberRoleType.HEAD_OF_DEPARTMENT or ms.role.is_leadership:
                        if ms.member_id not in head_ids:
                            head_ids.add(ms.member_id)
                            heads.append(_person(ms.member, ms.role.code or "", ms.role.name))
                if not heads and dept.head_member_id and dept.head_member is not None:
                    rc, rn = _member_role_on(dept.head_member_id, dept_id)
                    heads.append(_person(dept.head_member, rc, rn))
                    head_ids.add(dept.head_member_id)

                # Build 2-level subsystem tree for this (project, dept)
                dept_subs = [s for s in proj_subs if s.org_unit_id == dept_id]
                dept_sub_ids = {s.id for s in dept_subs}
                children_map: dict[int, list[Subsystem]] = defaultdict(list)
                top_subs: list[Subsystem] = []
                for s in dept_subs:
                    if s.parent_subsystem_id and s.parent_subsystem_id in dept_sub_ids:
                        children_map[s.parent_subsystem_id].append(s)
                    else:
                        top_subs.append(s)

                serialized_subs: list[dict] = []
                for s in top_subs:
                    s_main, s_junior = _sub_members(s.id, dept_id)
                    child_nodes: list[dict] = []
                    for c in children_map.get(s.id, []):
                        c_main, c_junior = _sub_members(c.id, dept_id)
                        child_nodes.append(
                            {
                                "id": c.id,
                                "code": c.code,
                                "name": c.name,
                                "status": c.status,
                                "main_members": c_main,
                                "junior_members": c_junior,
                            }
                        )
                    serialized_subs.append(
                        {
                            "id": s.id,
                            "code": s.code,
                            "name": s.name,
                            "status": s.status,
                            "main_members": s_main,
                            "junior_members": s_junior,
                            "children": child_nodes,
                        }
                    )

                # Members of this department not assigned to any subsystem in this technical team
                assigned_in_team = assigned_members_by_team_dept.get((proj.org_unit_id, dept_id), set())
                unassigned_main: list[dict] = []
                unassigned_junior: list[dict] = []
                seen_unassigned: set[int] = set()
                for ms in sorted(dept_ms, key=lambda m: (m.member.first_name, m.member.last_name)):
                    if ms.member_id in head_ids or ms.member_id in assigned_in_team or ms.member_id in seen_unassigned:
                        continue
                    seen_unassigned.add(ms.member_id)
                    entry = _person(ms.member, ms.role.code or "", ms.role.name)
                    if ms.member_level == MemberLevel.JUNIOR:
                        unassigned_junior.append(entry)
                    else:
                        unassigned_main.append(entry)

                result.append(
                    {
                        "id": dept.id,
                        "code": dept.code,
                        "name": dept.name,
                        "type": dept.type,
                        "heads": heads,
                        "subsystems": serialized_subs,
                        "unassigned_main_members": unassigned_main,
                        "unassigned_junior_members": unassigned_junior,
                    }
                )
            return result

        def _serialize_project(proj: Project) -> dict:
            return {
                "id": proj.id,
                "code": proj.code,
                "name": proj.name,
                "project_type": proj.project_type,
                "hierarchy_role": proj.hierarchy_role,
                "status": proj.status,
                "health": project_health(proj, today),
                "org_unit": _unit_ref(proj.org_unit),
                "project_manager": _project_manager_for(proj),
                "team_board": _team_board_for(proj.org_unit_id),
                "departments": _departments_for(proj),
            }

        parts_by_parent: dict[int, list[Project]] = defaultdict(list)
        programs_raw: list[Project] = []
        for p in projects:
            if p.hierarchy_role == ProjectHierarchyRole.PROGRAM:
                programs_raw.append(p)
            elif p.parent_project_id is not None:
                parts_by_parent[p.parent_project_id].append(p)

        # Order child Parts deterministically by name then id (e.g. EV before IC naturally).
        programs: list[dict] = []
        for prog in programs_raw:
            parts = sorted(
                parts_by_parent.get(prog.id, []),
                key=lambda part: (part.name.lower(), part.id),
            )
            programs.append(
                {
                    "id": prog.id,
                    "code": prog.code,
                    "name": prog.name,
                    "project_type": prog.project_type,
                    "hierarchy_role": prog.hierarchy_role,
                    "status": prog.status,
                    "health": project_health(prog, today),
                    "org_unit": _unit_ref(prog.org_unit),
                    "project_manager": _project_manager_for(prog),
                    "team_board": _team_board_for(prog.org_unit_id),
                    "departments": _departments_for(prog),
                    "parts": [_serialize_project(part) for part in parts],
                }
            )

        return {
            "org_unit": _unit_ref(root_unit),
            "department_heads": dept_heads,
            "programs": programs,
        }
