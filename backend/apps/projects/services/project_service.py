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
    Role,
    RoleScope,
)
from apps.members.rules import charter_problems
from apps.members.services import GroupSyncService, OrgUnitService
from apps.projects.models import Project, ProjectCategory, ProjectKind, ProjectStatus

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
    def validate_category_and_kind(
        category: str,
        project_kind: str,
        parent_project: Project | None,
        instance: Project | None = None,
    ) -> None:
        errors: dict[str, str] = {}

        if category == ProjectCategory.CLUB and project_kind != ProjectKind.CLUB:
            errors["project_kind"] = _("Club projects must have project_kind='club'.")
        elif (
            category == ProjectCategory.FORMULA_STUDENT
            and project_kind != ProjectKind.TECHNICAL_PROGRAM
        ):
            errors["project_kind"] = _(
                "Formula Student program containers must have project_kind='technical_program'."
            )
        elif category in (ProjectCategory.IC, ProjectCategory.EV) and (
            project_kind != ProjectKind.TECHNICAL_PART
        ):
            errors["project_kind"] = _(
                "IC and EV projects must have project_kind='technical_part'."
            )
        elif category == ProjectCategory.COMPLEMENTARY and project_kind not in (
            ProjectKind.TECHNICAL_STANDALONE,
            ProjectKind.TECHNICAL_PART,
        ):
            errors["project_kind"] = _(
                "Complementary technical projects must have project_kind='technical_standalone' "
                "or 'technical_part'."
            )

        if parent_project is not None:
            if instance is not None and parent_project.pk == instance.pk:
                errors["parent_project_id"] = _("A project cannot be its own parent.")
            elif project_kind != ProjectKind.TECHNICAL_PART:
                errors["parent_project_id"] = _(
                    "Only technical program parts (project_kind='technical_part') may have a parent_project."
                )
            elif parent_project.project_kind != ProjectKind.TECHNICAL_PROGRAM:
                errors["parent_project_id"] = _(
                    "parent_project must be a main technical program (project_kind='technical_program')."
                )

        if (
            instance is not None
            and instance.project_kind == ProjectKind.TECHNICAL_PROGRAM
            and project_kind != ProjectKind.TECHNICAL_PROGRAM
            and instance.sub_projects.exists()
        ):
            errors["project_kind"] = _(
                "Cannot change project_kind away from 'technical_program' while child sub_projects exist."
            )

        if errors:
            raise ValidationError(errors)

    @staticmethod
    def validate_org_unit_ownership(
        project_kind: str,
        org_unit: OrgUnit,
        parent_project: Project | None,
        *,
        instance: Project | None = None,
    ) -> None:
        if project_kind == ProjectKind.CLUB:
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

        # Technical projects (technical_program, technical_part, technical_standalone)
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

        if project_kind == ProjectKind.TECHNICAL_STANDALONE:
            conflict_qs = Project.objects.filter(
                org_unit=org_unit,
                status__in=[
                    ProjectStatus.PLANNED,
                    ProjectStatus.ACTIVE,
                    ProjectStatus.ON_HOLD,
                ],
            )
            if instance is not None:
                conflict_qs = conflict_qs.exclude(pk=instance.pk)
            if conflict_qs.exists():
                raise ValidationError(
                    {
                        "org_unit_id": _(
                            "Each standalone technical project must own its own dedicated "
                            "technical_team org unit (selected unit is already owned by another active project)."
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
        """Create a Project enforcing kind/hierarchy, org_unit, date, and PM rules."""
        payload = dict(data)
        departments = payload.pop("departments", None)

        category = payload.get("category")
        parent_project = payload.get("parent_project")
        project_kind = payload.get("project_kind") or Project.infer_project_kind(
            category, parent_project=parent_project
        )
        payload["project_kind"] = project_kind

        cls.validate_category_and_kind(category, project_kind, parent_project)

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
                "A technical program part must share its parent program's owning org_unit."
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

        if strict_org_ownership:
            cls.validate_org_unit_ownership(project_kind, org_unit, parent_project)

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
        """Update a Project enforcing hierarchy, org ownership, date, and PM invariants."""
        payload = dict(data)
        departments = payload.pop("departments", None)
        prev_pm_id = project.project_manager_id
        prev_status = project.status

        category = payload.get("category", project.category)
        parent_project = payload.get("parent_project", project.parent_project)
        if "project_kind" in payload:
            project_kind = payload["project_kind"]
        elif "category" in payload and payload["category"] != project.category:
            project_kind = Project.infer_project_kind(category, parent_project=parent_project)
            payload["project_kind"] = project_kind
        else:
            project_kind = project.project_kind

        cls.validate_category_and_kind(
            category, project_kind, parent_project, instance=project
        )

        org_unit = payload.get("org_unit", project.org_unit)
        errors: dict[str, str] = {}
        if org_unit is None:
            errors["org_unit_id"] = _("org_unit_id cannot be null.")
        elif "org_unit" in payload and not org_unit.is_active:
            errors["org_unit_id"] = _("Selected org_unit must be active.")
        elif parent_project is not None and org_unit.pk != parent_project.org_unit_id:
            errors["org_unit_id"] = _(
                "A technical program part must share its parent program's owning org_unit."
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

        if strict_org_ownership and (
            "org_unit" in payload or "project_kind" in payload or "category" in payload
        ):
            cls.validate_org_unit_ownership(
                project_kind, org_unit, parent_project, instance=project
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
