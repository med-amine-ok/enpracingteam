from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework.exceptions import ValidationError

from apps.members.access import scope_of
from apps.members.models import (
    CLUB_UNIT_TYPES,
    TECHNICAL_TEAM_TYPES,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleScope,
)
from apps.members.rules import charter_problems
from apps.members.services import GroupSyncService, OrgUnitService
from apps.projects.models import Project, ProjectHierarchyRole, ProjectStatus, ProjectType

LAUNCHED_STATUSES = frozenset(
    {ProjectStatus.ACTIVE, ProjectStatus.COMPLETED, ProjectStatus.ON_HOLD}
)

# The role the Board gives a project manager it names (seed_roles), and the unit where the cars' managers hold it.
PROJECT_MANAGER_ROLE = "project-manager"
PROJECT_DEPARTMENT = "dept-projet"


def give_manager_role(project: Project) -> None:
    """The Board names project managers (charter art. 2 and 6, decision D-025): one whose roles do not allow
    it yet gets the Project Manager role, in the project's unit or the nearest one above it taking the club's roles
    (the Project Department for the cars), with Charter Art. 13/14 checks enforced."""
    manager = project.project_manager
    if manager is None or Membership.objects.filter(
        member=manager, end_date__isnull=True, role__can_be_project_manager=True
    ).exists():
        return
    role = (
        Role.objects.filter(code=PROJECT_MANAGER_ROLE).first()
        or Role.objects.filter(can_be_project_manager=True, scope=RoleScope.CLUB).order_by("pk").first()
    )
    unit = project.org_unit
    while role is not None and unit is not None and scope_of(unit) != role.scope:
        unit = unit.parent
    unit = unit or OrgUnit.objects.filter(code=PROJECT_DEPARTMENT).first()
    if role is None or unit is None:
        raise ValidationError(
            {"project_manager_id": _("This member cannot be a project manager: none of their roles allows it.")}
        )
    membership = Membership.objects.create(
        member=manager,
        org_unit=unit,
        role=role,
        start_date=timezone.localdate(),
        is_primary=False,
    )
    problems = charter_problems(membership)
    if problems:  # the save's atomic transaction rolls back the project too
        raise ValidationError({"project_manager_id": problems})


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
        if org_unit.type not in TECHNICAL_TEAM_TYPES:
            raise ValidationError(
                {
                    "org_unit_id": _(
                        "Technical projects must belong to a technical team org unit "
                        "('fs_team' or 'technical_team', got '%(type)s')."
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
            if instance is not None:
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

    @classmethod
    def create(
        cls,
        actor,
        data: dict,
        *,
        strict_org_ownership: bool = True,
        require_pm_for_launched: bool = True,
        auto_grant_pm_role: bool = True,
    ) -> Project:
        """Create a Project enforcing project_type, Program/Part hierarchy, org_unit, date, and PM rules."""
        payload = dict(data)
        departments = payload.pop("departments", None)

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

        status_val = payload.get("status", ProjectStatus.PLANNED)
        pm = payload.get("project_manager")
        if require_pm_for_launched and status_val in LAUNCHED_STATUSES and pm is None:
            errors["project_manager_id"] = _(
                "A designated project_manager_id is required when creating an active or launched project."
            )
        elif pm is not None and not pm.is_active:
            errors["project_manager_id"] = _("Selected project manager account is inactive.")

        if errors:
            raise ValidationError(errors)

        project_type = payload.get("project_type") or Project.infer_project_type(org_unit)
        if "hierarchy_role" in payload:
            hierarchy_role = payload["hierarchy_role"]
            if hierarchy_role == "":
                hierarchy_role = None
        else:
            hierarchy_role = Project.infer_hierarchy_role(
                project_type=project_type,
                parent_project=parent_project,
            )
        payload["project_type"] = project_type
        payload["hierarchy_role"] = hierarchy_role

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
                season=payload.get("season"),
            )

        with transaction.atomic():
            project = Project.objects.create(**payload)
            if departments is not None:
                cls.sync_departments(project, departments)
            if project.project_manager_id is not None:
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
