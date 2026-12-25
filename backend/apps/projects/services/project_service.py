from __future__ import annotations

from django.contrib.auth.models import Group
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework.exceptions import ValidationError

from apps.members.access import TEAM_MANAGER_ROLE, scope_of
from apps.members.models import (
    CLUB_UNIT_TYPES,
    MemberRoleType,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleCapability,
    RoleScope,
    RoleScopeLevel,
)
from apps.members.rules import charter_problems
from apps.members.services import GroupSyncService, OrgUnitService, RoleService
from apps.projects.models import Project, ProjectHierarchyRole, ProjectStatus, ProjectType

LAUNCHED_STATUSES = frozenset(
    {ProjectStatus.ACTIVE, ProjectStatus.COMPLETED, ProjectStatus.ON_HOLD}
)

# The role the Board gives a project manager it names (seed_roles), and the unit where the cars' managers hold it.
PROJECT_MANAGER_ROLE = "project-manager"
PROJECT_DEPARTMENT = "dept-projet"


def give_manager_role(project: Project) -> None:
    """SEC-C02 fix: Project Manager authority derives strictly from `Project.project_manager`
    and `ProjectMember(is_project_manager=True)` — never auto-creates a `dept-projet`
    HEAD_OF_DEPARTMENT membership that would pierce cross-team (FS <-> MATE ROV) isolation."""
    return None


class ProjectDeleteBlockedError(ValidationError):
    """Raised when a Project cannot be deleted due to linked child/protected records."""

    def __init__(self, blocking_relations: dict[str, int]):
        self.message = _("Cannot delete project because it still has linked records.")
        self.blocking_relations = dict(blocking_relations)
        super().__init__(
            {
                "detail": self.message,
                "blocking_relations": self.blocking_relations,
            }
        )


class ProjectService:
    """
    Domain service governing Project lifecycle, program/part hierarchy invariants,
    organizational ownership boundaries, department participation sync, mandatory PM
    enforcement, and safe deletion.
    """

    @staticmethod
    def validate_type_and_hierarchy(
        project_type: str,
        hierarchy_role: str | None,
        parent_project: Project | None,
        *,
        org_unit: OrgUnit | None = None,
        instance: Project | None = None,
    ) -> None:
        errors: dict[str, str] = {}

        if project_type not in ProjectType.values:
            errors["project_type"] = _(
                "Invalid project_type '%(type)s'. Expected 'club' or 'technical'."
            ) % {"type": project_type}

        if org_unit is not None and project_type in ProjectType.values:
            expected_type = Project.infer_project_type(org_unit)
            if project_type != expected_type:
                if expected_type == ProjectType.CLUB:
                    errors["project_type"] = _(
                        "Projects created under club departments or club poles must have project_type='club'."
                    )
                else:
                    errors["project_type"] = _(
                        "Projects created outside club departments must have project_type='technical'."
                    )

        if project_type == ProjectType.CLUB:
            if hierarchy_role is not None:
                errors["hierarchy_role"] = _(
                    "Club projects cannot have a hierarchy_role (must be null)."
                )
            if parent_project is not None:
                errors["parent_project_id"] = _(
                    "Club projects cannot have a parent_project."
                )
        elif project_type == ProjectType.TECHNICAL:
            if hierarchy_role not in ProjectHierarchyRole.values:
                errors["hierarchy_role"] = _(
                    "Invalid hierarchy_role '%(role)s' for a Technical project. Expected 'program' or 'part'."
                ) % {"role": hierarchy_role}
            elif hierarchy_role == ProjectHierarchyRole.PART:
                if parent_project is None:
                    errors["parent_project_id"] = _(
                        "A Part project (hierarchy_role='part') must reference a parent Technical Program."
                    )
                elif instance is not None and parent_project.pk == instance.pk:
                    errors["parent_project_id"] = _("A project cannot be its own parent.")
                elif (
                    parent_project.project_type != ProjectType.TECHNICAL
                    or parent_project.hierarchy_role != ProjectHierarchyRole.PROGRAM
                ):
                    errors["parent_project_id"] = _(
                        "parent_project must be a Technical Program (hierarchy_role='program')."
                    )
            elif parent_project is not None:
                errors["parent_project_id"] = _(
                    "Only Part projects (hierarchy_role='part') may have a parent_project."
                )

        if (
            instance is not None
            and instance.hierarchy_role == ProjectHierarchyRole.PROGRAM
            and hierarchy_role != ProjectHierarchyRole.PROGRAM
            and instance.sub_projects.exists()
        ):
            errors["hierarchy_role"] = _(
                "Cannot change hierarchy_role away from 'program' while child Parts exist."
            )

        if errors:
            raise ValidationError(errors)

    @staticmethod
    def validate_related_technical_project(
        project_type: str,
        related_technical_project: Project | None,
        *,
        instance: Project | None = None,
    ) -> None:
        if related_technical_project is None:
            return
        if project_type != ProjectType.CLUB:
            raise ValidationError(
                {
                    "related_technical_project_id": _(
                        "Only Club projects can be linked to a related technical project."
                    )
                }
            )
        if instance is not None and related_technical_project.pk == instance.pk:
            raise ValidationError(
                {"related_technical_project_id": _("A project cannot be related to itself.")}
            )
        if related_technical_project.project_type != ProjectType.TECHNICAL:
            raise ValidationError(
                {
                    "related_technical_project_id": _(
                        "related_technical_project must be a Technical project (Program or Part)."
                    )
                }
            )

    @staticmethod
    def validate_org_unit_ownership(
        project_type: str,
        hierarchy_role: str | None,
        org_unit: OrgUnit,
        parent_project: Project | None,
        *,
        season=None,
        instance: Project | None = None,
    ) -> None:
        if project_type == ProjectType.CLUB:
            if org_unit.type not in CLUB_UNIT_TYPES:
                raise ValidationError(
                    {
                        "org_unit_id": _(
                            "Club projects must belong to a club_department or club_pole (got '%(type)s')."
                        )
                        % {"type": org_unit.type}
                    }
                )
            return

        # Technical projects (program or part)
        if org_unit.type != OrgUnitType.TECHNICAL_TEAM:
            raise ValidationError(
                {
                    "org_unit_id": _(
                        "Technical projects must belong to a technical team org unit "
                        "('technical_team', got '%(type)s')."
                    )
                    % {"type": org_unit.type}
                }
            )

        proj_dept = OrgUnitService.get_project_department()
        if proj_dept is not None and org_unit.parent_id != proj_dept.id:
            raise ValidationError(
                {
                    "org_unit_id": _(
                        "Technical project owning org unit '%(unit)s' must be directly under '%(dept)s'."
                    )
                    % {"unit": org_unit.name, "dept": proj_dept.name}
                }
            )

        if (
            hierarchy_role == ProjectHierarchyRole.PROGRAM
            and org_unit.type == OrgUnitType.TECHNICAL_TEAM
        ):
            if instance is None:
                # A Program has its own unit: a new season is a new Program with a new unit.
                if Project.objects.filter(
                    org_unit=org_unit, hierarchy_role=ProjectHierarchyRole.PROGRAM
                ).exists():
                    raise ValidationError(
                        {
                            "org_unit_id": _(
                                "This unit already has its Program. Create a Part in that Program, "
                                "or a new Program with its own unit."
                            )
                        }
                    )
                return
            conflict_qs = Project.objects.filter(
                org_unit=org_unit,
                hierarchy_role=ProjectHierarchyRole.PROGRAM,
                status__in=[
                    ProjectStatus.PLANNED,
                    ProjectStatus.ACTIVE,
                    ProjectStatus.ON_HOLD,
                ],
            )
            if season is not None:
                conflict_qs = conflict_qs.filter(season=season)
            else:
                conflict_qs = conflict_qs.filter(season__isnull=True)
            conflict_qs = conflict_qs.exclude(pk=instance.pk)
            if conflict_qs.exists():
                raise ValidationError(
                    {
                        "org_unit_id": _(
                            "This technical_team org unit already owns an active Program for the selected season. "
                            "Create a child Part under that Program, or target a different season or technical team."
                        )
                    }
                )

    @staticmethod
    def season_for_new_project(parent_project: Project | None, season):
        """The season of a project being created: a Part has the one of its Program."""
        if parent_project is None:
            return season
        if season is not None and season.pk != parent_project.season_id:
            raise ValidationError({"season_id": _("A Part has the same season as its Program.")})
        return parent_project.season

    @staticmethod
    def sync_departments(project: Project, departments) -> None:
        """Keep legacy `Project.departments` M2M and canonical `task_management.ProjectDepartment` in sync."""
        from apps.task_management.models import ProjectDepartment, WorkOrder

        dept_list = list(departments)
        dept_ids = {d.pk if hasattr(d, "pk") else int(d) for d in dept_list}
        project.departments.set(dept_ids)

        existing = {
            pd.org_unit_id: pd
            for pd in ProjectDepartment.objects.filter(project=project)
        }
        for dept_id in dept_ids:
            if dept_id not in existing:
                ProjectDepartment.objects.get_or_create(project=project, org_unit_id=dept_id)

        for old_id, pd in existing.items():
            if old_id not in dept_ids:
                if not WorkOrder.objects.filter(project=project, department_id=old_id).exists():
                    pd.delete()

    @staticmethod
    def resolve_team_board_config() -> dict:
        """
        Dynamically resolve canonical Team Board department and predefined leadership role
        templates from existing database entities (zero hardcoded IDs or project codes).
        Used by both ProjectService and ProjectWizardService as the single source of truth.
        """
        admins_group, _ = Group.objects.get_or_create(name="Admins")

        sample_board = (
            OrgUnit.objects.filter(
                is_active=True,
                type=OrgUnitType.TECHNICAL_DEPARTMENT,
                parent__type=OrgUnitType.TECHNICAL_TEAM,
                memberships__end_date__isnull=True,
                memberships__role__role_type=MemberRoleType.ADMIN,
            )
            .order_by("id")
            .first()
        )
        dept_name = sample_board.name if sample_board is not None else "Team Board"
        dept_short = (
            sample_board.short_name
            if (sample_board is not None and sample_board.short_name)
            else "TB"
        )

        lead_tpl = (
            Role.objects.filter(
                project__isnull=True,
                scope=RoleScope.TECHNICAL,
                role_type=MemberRoleType.ADMIN,
                can_be_project_manager=True,
            )
            .select_related("permission_group")
            .order_by("id")
            .first()
        )
        mgr_tpl = (
            Role.objects.filter(
                project__isnull=True,
                scope=RoleScope.TECHNICAL,
                role_type=MemberRoleType.ADMIN,
                can_be_project_manager=False,
                code=TEAM_MANAGER_ROLE,
            )
            .select_related("permission_group")
            .first()
            or Role.objects.filter(
                project__isnull=True,
                scope=RoleScope.TECHNICAL,
                role_type=MemberRoleType.ADMIN,
                can_be_project_manager=False,
                name__icontains="manager",
            )
            .select_related("permission_group")
            .order_by("id")
            .first()
        )

        lead_group = (
            lead_tpl.permission_group
            if (lead_tpl is not None and lead_tpl.permission_group_id)
            else admins_group
        )
        mgr_group = (
            mgr_tpl.permission_group
            if (mgr_tpl is not None and mgr_tpl.permission_group_id)
            else admins_group
        )

        return {
            "department": {
                "name": dept_name,
                "short_name": dept_short,
                "type": OrgUnitType.TECHNICAL_DEPARTMENT,
            },
            "team_lead_role": {
                "name": lead_tpl.name if lead_tpl is not None else "Team Lead",
                "role_type": MemberRoleType.ADMIN,
                "scope": RoleScope.TECHNICAL,
                "permission_group_id": lead_group.id,
                "permission_group_name": lead_group.name,
                "default_scope_level": (
                    lead_tpl.default_scope_level if lead_tpl is not None else RoleScopeLevel.BRANCH
                ),
                "can_be_project_manager": True,
                "is_leadership": True,
                "mandatory": True,
            },
            "team_manager_role": {
                "name": mgr_tpl.name if mgr_tpl is not None else "Team Manager",
                "role_type": MemberRoleType.ADMIN,
                "scope": RoleScope.TECHNICAL,
                "permission_group_id": mgr_group.id,
                "permission_group_name": mgr_group.name,
                "default_scope_level": (
                    mgr_tpl.default_scope_level if mgr_tpl is not None else RoleScopeLevel.BRANCH
                ),
                "can_be_project_manager": False,
                "is_leadership": True,
                "mandatory": False,
            },
        }

    @classmethod
    def find_team_board(cls, team_org_unit: OrgUnit | None) -> OrgUnit | None:
        """
        Dynamically locate the active Team Board technical_department under `team_org_unit`.
        Identified by active ADMIN memberships, scoped PM-eligible ADMIN roles, or canonical name.
        """
        if team_org_unit is None or team_org_unit.type != OrgUnitType.TECHNICAL_TEAM:
            return None
        children = list(
            OrgUnit.objects.filter(
                parent=team_org_unit,
                is_active=True,
                type=OrgUnitType.TECHNICAL_DEPARTMENT,
            ).order_by("id")
        )
        if not children:
            return None
        child_ids = [c.id for c in children]
        admin_unit_ids = set(
            Membership.objects.filter(
                org_unit_id__in=child_ids,
                end_date__isnull=True,
                role__role_type=MemberRoleType.ADMIN,
            ).values_list("org_unit_id", flat=True)
        )
        for c in children:
            if c.id in admin_unit_ids:
                return c
        scoped_lead_unit_ids = set(
            Role.objects.filter(
                org_unit_id__in=child_ids,
                role_type=MemberRoleType.ADMIN,
                can_be_project_manager=True,
            ).values_list("org_unit_id", flat=True)
        )
        for c in children:
            if c.id in scoped_lead_unit_ids:
                return c
        cfg = cls.resolve_team_board_config()
        board_name_lower = cfg["department"]["name"].strip().lower()
        for c in children:
            if c.name.strip().lower() == board_name_lower:
                return c
        return None

    @classmethod
    def ensure_program_team_board(
        cls,
        actor,
        project: Project,
        *,
        team_board_unit: OrgUnit | None = None,
        team_lead_role: Role | None = None,
        team_manager_role: Role | None = None,
        team_manager_member=None,
    ) -> tuple[OrgUnit, Role, Role]:
        """
        Enforce canonical Program governance on creation:
          1. Ensure a Team Board technical_department exists under `project.org_unit` and is linked
             to the Program's departments (`Project.departments` + `ProjectDepartment`).
          2. Ensure Team Lead (mandatory, `can_be_project_manager=True`) and Team Manager (optional,
             `can_be_project_manager=False`) roles exist for this Team Board (Program-scoped when new,
             so `Team Manager` stays strictly team-isolated and never leaks Club Admin rights).
          3. Assign `project.project_manager` as the canonical Team Lead on Team Board and sync a
             SINGLE `ProjectMember(is_project_manager=True, role_ref=team_lead_role, org_unit=team_board)`
             row — zero duplication with club-level `Project Manager`.
          4. Never auto-assign Team Manager to Team Lead; only assign if `team_manager_member` is
             explicitly supplied and distinct from Team Lead.
        """
        from apps.projects.models import ProjectMemberScope
        from .project_member_service import ProjectMemberService

        cfg = cls.resolve_team_board_config()
        dept_cfg = cfg["department"]
        lead_cfg = cfg["team_lead_role"]
        mgr_cfg = cfg["team_manager_role"]

        # 1. Ensure Team Board OrgUnit under project.org_unit (dynamically flagged `is_team_board=True`)
        board = team_board_unit or cls.find_team_board(project.org_unit)
        if board is None:
            board = OrgUnitService.create(
                actor,
                {
                    "name": dept_cfg["name"],
                    "short_name": dept_cfg["short_name"],
                    "type": OrgUnitType.TECHNICAL_DEPARTMENT,
                    "parent": project.org_unit,
                    "is_team_board": True,
                },
            )
        elif not board.is_team_board:
            board.is_team_board = True
            board.save(update_fields=["is_team_board"])
        # Ensure Team Board is part of the Program's departments without dropping any existing depts
        current_dept_ids = list(project.departments.values_list("id", flat=True))
        if board.id not in current_dept_ids:
            cls.sync_departments(project, current_dept_ids + [board.id])
        else:
            from apps.task_management.models import ProjectDepartment

            ProjectDepartment.objects.get_or_create(project=project, org_unit=board)

        # 2. Ensure canonical Team Lead (mandatory) and Team Manager (optional) roles on Team Board
        if team_lead_role is None:
            existing_lead_ms = (
                Membership.objects.filter(
                    org_unit=board,
                    end_date__isnull=True,
                    role__role_type=MemberRoleType.ADMIN,
                    role__can_be_project_manager=True,
                )
                .select_related("role")
                .order_by("id")
                .first()
            )
            if existing_lead_ms is not None:
                team_lead_role = existing_lead_ms.role
            else:
                existing_scoped_lead = (
                    Role.objects.filter(
                        org_unit=board,
                        project=project,
                        role_type=MemberRoleType.ADMIN,
                        can_be_project_manager=True,
                    )
                    .order_by("id")
                    .first()
                )
                if existing_scoped_lead is not None:
                    team_lead_role = existing_scoped_lead
                else:
                    lead_grp = Group.objects.get(pk=lead_cfg["permission_group_id"])
                    team_lead_role = RoleService.create(
                        actor,
                        {
                            "name": lead_cfg["name"],
                            "scope": RoleScope.TECHNICAL,
                            "role_type": MemberRoleType.ADMIN,
                            "default_scope_level": lead_cfg["default_scope_level"],
                            "permission_group": lead_grp,
                            "org_unit": board,
                            "project": project,
                            "is_leadership": True,
                            "can_be_project_manager": True,
                            "grants_executive_bureau": False,
                            "capabilities": [RoleCapability.RANKING_TEAM_ACCESS],
                        },
                    )

        if team_manager_role is None:
            existing_scoped_mgr = (
                Role.objects.filter(
                    org_unit=board,
                    project=project,
                    role_type=MemberRoleType.ADMIN,
                    can_be_project_manager=False,
                )
                .order_by("id")
                .first()
            )
            if existing_scoped_mgr is not None:
                team_manager_role = existing_scoped_mgr
            else:
                mgr_grp = Group.objects.get(pk=mgr_cfg["permission_group_id"])
                team_manager_role = RoleService.create(
                    actor,
                    {
                        "name": mgr_cfg["name"],
                        "scope": RoleScope.TECHNICAL,
                        "role_type": MemberRoleType.ADMIN,
                        "default_scope_level": mgr_cfg["default_scope_level"],
                        "permission_group": mgr_grp,
                        "org_unit": board,
                        "project": project,
                        "is_leadership": True,
                        "can_be_project_manager": False,
                        "grants_executive_bureau": False,
                        "capabilities": [
                            RoleCapability.RANKING_TEAM_ACCESS,
                            RoleCapability.RANKING_TEAM_PUBLISH,
                            RoleCapability.MEETINGS_DECIDE_EXCUSES,
                        ],
                    },
                )

        # 3. Assign Project Manager as canonical Team Lead on Team Board (zero redundancy!)
        pm = project.project_manager
        if pm is not None:
            has_board_lead = Membership.objects.filter(
                member=pm,
                org_unit=board,
                role__can_be_project_manager=True,
                role__role_type=MemberRoleType.ADMIN,
                end_date__isnull=True,
            ).exists()
            if not has_board_lead:
                has_primary = Membership.objects.filter(
                    member=pm, is_primary=True, end_date__isnull=True
                ).exists()
                ms = Membership.objects.create(
                    member=pm,
                    org_unit=board,
                    role=team_lead_role,
                    start_date=timezone.localdate(),
                    is_primary=not has_primary,
                )
                problems = charter_problems(ms)
                if problems:
                    raise ValidationError({"project_manager_id": problems})

            ProjectMemberService.sync_pm_row_for_project(
                project,
                actor=actor,
                preferred_role=team_lead_role,
                preferred_org_unit=board,
            )
            GroupSyncService.sync_member(pm.pk, sync_staff=True)

        # 4. Optional Team Manager assignment (never auto-assigned to Team Lead)
        if team_manager_member is not None:
            if pm is not None and team_manager_member.pk == pm.pk:
                raise ValidationError(
                    {
                        "team_manager_id": _(
                            "Team Manager is a distinct role from Team Lead and should not be assigned to the same person."
                        )
                    }
                )
            if not Membership.objects.filter(
                member=team_manager_member,
                org_unit=board,
                role=team_manager_role,
                end_date__isnull=True,
            ).exists():
                has_primary = Membership.objects.filter(
                    member=team_manager_member, is_primary=True, end_date__isnull=True
                ).exists()
                ms = Membership.objects.create(
                    member=team_manager_member,
                    org_unit=board,
                    role=team_manager_role,
                    start_date=timezone.localdate(),
                    is_primary=not has_primary,
                )
                problems = charter_problems(ms)
                if problems:
                    raise ValidationError({"team_manager_id": problems})
            ProjectMemberService.add_member(
                actor,
                project,
                {
                    "member": team_manager_member,
                    "role_ref": team_manager_role,
                    "scope_type": ProjectMemberScope.DEPARTMENT,
                    "org_unit": board,
                    "is_project_manager": False,
                },
                notify=False,
            )
            GroupSyncService.sync_member(team_manager_member.pk, sync_staff=True)

        return board, team_lead_role, team_manager_role

    @classmethod
    def create(
        cls,
        actor,
        data: dict,
        *,
        strict_org_ownership: bool = True,
        require_pm_for_launched: bool = True,
        auto_grant_pm_role: bool = True,
        ensure_team_board: bool = True,
    ) -> Project:
        """Create a Project enforcing project_type, Program/Part hierarchy, Team Board, org_unit, date, and PM rules."""
        payload = dict(data)
        departments = payload.pop("departments", None)
        team_manager_member = payload.pop("team_manager", None)

        parent_project = payload.get("parent_project")
        org_unit = payload.get("org_unit")
        if org_unit is None and parent_project is not None:
            org_unit = parent_project.org_unit
            payload["org_unit"] = org_unit

        errors: dict[str, str] = {}
        if org_unit is None:
            errors["org_unit_id"] = _("org_unit_id is required.")
        elif not org_unit.is_active:
            errors["org_unit_id"] = _("Selected org_unit must be active.")
        elif parent_project is not None and org_unit.pk != parent_project.org_unit_id:
            errors["org_unit_id"] = _(
                "A Part project must share its parent Program's owning org_unit."
            )

        start_date = payload.get("start_date")
        end_date = payload.get("end_date")
        if start_date and end_date and end_date < start_date:
            errors["end_date"] = _("The end date cannot be before the start date.")

        project_type = payload.get("project_type") or (
            Project.infer_project_type(org_unit) if org_unit is not None else ProjectType.CLUB
        )
        if "hierarchy_role" in payload:
            hierarchy_role = payload["hierarchy_role"]
            if hierarchy_role == "":
                hierarchy_role = None
        else:
            hierarchy_role = Project.infer_hierarchy_role(
                project_type=project_type,
                parent_project=parent_project,
            )

        is_program = (
            project_type == ProjectType.TECHNICAL
            and hierarchy_role == ProjectHierarchyRole.PROGRAM
        )

        status_val = payload.get("status", ProjectStatus.PLANNED)
        pm = payload.get("project_manager")
        if is_program and pm is None:
            errors["project_manager_id"] = _(
                "A Technical Program requires a Team Lead (Project Manager) assigned to its Team Board."
            )
        elif require_pm_for_launched and status_val in LAUNCHED_STATUSES and pm is None:
            errors["project_manager_id"] = _(
                "A designated project_manager_id is required when creating an active or launched project."
            )
        elif pm is not None and not pm.is_active:
            errors["project_manager_id"] = _("Selected project manager account is inactive.")

        if errors:
            raise ValidationError(errors)

        payload["project_type"] = project_type
        payload["hierarchy_role"] = hierarchy_role
        payload["season"] = cls.season_for_new_project(parent_project, payload.get("season"))

        cls.validate_type_and_hierarchy(
            project_type, hierarchy_role, parent_project, org_unit=org_unit
        )
        cls.validate_related_technical_project(
            project_type, payload.get("related_technical_project")
        )

        if strict_org_ownership:
            cls.validate_org_unit_ownership(
                project_type,
                hierarchy_role,
                org_unit,
                parent_project,
            )

        with transaction.atomic():
            project = Project.objects.create(**payload)
            if departments is not None:
                cls.sync_departments(project, departments)
            if is_program and ensure_team_board:
                cls.ensure_program_team_board(
                    actor,
                    project,
                    team_manager_member=team_manager_member,
                )
            elif project.project_manager_id is not None:
                if auto_grant_pm_role:
                    give_manager_role(project)
                from .project_member_service import ProjectMemberService

                ProjectMemberService.sync_pm_row_for_project(project, actor=actor)
                GroupSyncService.sync_member(project.project_manager_id, sync_staff=True)

        return project

    @classmethod
    def update(
        cls,
        actor,
        project: Project,
        data: dict,
        *,
        strict_org_ownership: bool = True,
        require_pm_for_launched: bool = True,
        auto_grant_pm_role: bool = True,
    ) -> Project:
        """Update a Project enforcing type/hierarchy, org ownership, date, and PM invariants."""
        payload = dict(data)
        departments = payload.pop("departments", None)
        prev_pm_id = project.project_manager_id
        prev_status = project.status

        org_unit = payload.get("org_unit", project.org_unit)
        parent_project = payload.get("parent_project", project.parent_project)

        if "project_type" in payload:
            project_type = payload["project_type"]
        elif "org_unit" in payload and org_unit is not None:
            project_type = Project.infer_project_type(org_unit)
            payload["project_type"] = project_type
        else:
            project_type = project.project_type

        if "hierarchy_role" in payload:
            hierarchy_role = payload["hierarchy_role"]
            if hierarchy_role == "":
                hierarchy_role = None
                payload["hierarchy_role"] = None
        elif project_type == ProjectType.CLUB:
            hierarchy_role = None
            payload["hierarchy_role"] = None
        elif "parent_project" in payload:
            hierarchy_role = (
                ProjectHierarchyRole.PART
                if parent_project is not None
                else ProjectHierarchyRole.PROGRAM
            )
            payload["hierarchy_role"] = hierarchy_role
        else:
            hierarchy_role = project.hierarchy_role

        errors: dict[str, str] = {}
        if org_unit is None:
            errors["org_unit_id"] = _("org_unit_id cannot be null.")
        elif "org_unit" in payload and not org_unit.is_active:
            errors["org_unit_id"] = _("Selected org_unit must be active.")
        elif parent_project is not None and org_unit.pk != parent_project.org_unit_id:
            errors["org_unit_id"] = _(
                "A Part project must share its parent Program's owning org_unit."
            )

        start_date = payload.get("start_date", project.start_date)
        end_date = payload.get("end_date", project.end_date)
        if start_date and end_date and end_date < start_date:
            errors["end_date"] = _("The end date cannot be before the start date.")

        new_status = payload.get("status", project.status)
        pm_explicitly_changed = "project_manager" in payload
        new_pm = payload.get("project_manager", project.project_manager)

        if require_pm_for_launched and pm_explicitly_changed and new_pm is None and new_status in LAUNCHED_STATUSES:
            errors["project_manager_id"] = _(
                "Cannot remove the project manager from an active or launched project."
            )
        elif (
            require_pm_for_launched
            and prev_status == ProjectStatus.PLANNED
            and new_status in LAUNCHED_STATUSES
            and new_pm is None
        ):
            errors["project_manager_id"] = _(
                "A project manager must be assigned before activating this project."
            )
        elif pm_explicitly_changed and new_pm is not None and not new_pm.is_active:
            errors["project_manager_id"] = _("Selected project manager account is inactive.")

        if errors:
            raise ValidationError(errors)

        cls.validate_type_and_hierarchy(
            project_type, hierarchy_role, parent_project, org_unit=org_unit, instance=project
        )
        cls.validate_related_technical_project(
            project_type,
            payload.get("related_technical_project", project.related_technical_project),
            instance=project,
        )

        if strict_org_ownership and (
            "org_unit" in payload
            or "project_type" in payload
            or "hierarchy_role" in payload
            or "season" in payload
        ):
            cls.validate_org_unit_ownership(
                project_type,
                hierarchy_role,
                org_unit,
                parent_project,
                season=payload.get("season", project.season),
                instance=project,
            )

        with transaction.atomic():
            for field, value in payload.items():
                setattr(project, field, value)
            project.save()

            if departments is not None:
                cls.sync_departments(project, departments)

            if prev_pm_id != project.project_manager_id:
                if project.project_manager_id is not None and auto_grant_pm_role:
                    give_manager_role(project)
                from .project_member_service import ProjectMemberService

                ProjectMemberService.sync_pm_row_for_project(project, actor=actor)

            affected_pms = {
                mid for mid in (prev_pm_id, project.project_manager_id) if mid is not None
            }
            if affected_pms and (
                prev_pm_id != project.project_manager_id or prev_status != project.status
            ):
                GroupSyncService.sync_members(affected_pms, sync_staff=True)

        return project

    @classmethod
    def delete(cls, actor, project: Project) -> None:
        """
        Safely delete a Project, returning a structured 400 error listing all
        blocking child/linked relations instead of crashing with ProtectedError (500).
        """
        blocking: dict[str, int] = {}

        sub_projects_count = project.sub_projects.count()
        if sub_projects_count:
            blocking["sub_projects"] = sub_projects_count

        subsystems_count = project.subsystems.count()
        if subsystems_count:
            blocking["subsystems"] = subsystems_count

        tasks_count = project.tasks.count()
        if tasks_count:
            blocking["tasks"] = tasks_count

        work_orders_count = project.work_orders.count()
        if work_orders_count:
            blocking["work_orders"] = work_orders_count

        if blocking:
            raise ProjectDeleteBlockedError(blocking)

        prev_pm_id = project.project_manager_id
        with transaction.atomic():
            project.delete()
            if prev_pm_id is not None:
                GroupSyncService.sync_member(prev_pm_id, sync_staff=True)
