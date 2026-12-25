"""DRF permission classes for apps.projects: unified Club/Technical-Team RBAC + Project Manager rules."""

from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.members.access import is_club_system_admin, is_technical_team_admin
from apps.projects.models import Project, ProjectMember

from .access import work_access_for


def is_project_manager_of(
    user, project: Project | None, *, include_parent_program: bool = True
) -> bool:
    """Return True if user is the designated active Project Manager of `project`
    (or, when `project` is a child Part and `include_parent_program=True`, of its parent Program)."""
    if not user or not getattr(user, "is_authenticated", False) or project is None:
        return False
    if project.project_manager_id == user.pk:
        return True
    project_ids = [project.pk]
    if include_parent_program and project.parent_project_id is not None:
        parent = getattr(project, "parent_project", None)
        if parent is not None and parent.project_manager_id == user.pk:
            return True
        project_ids.append(project.parent_project_id)
    return ProjectMember.objects.filter(
        project_id__in=project_ids,
        member_id=user.pk,
        is_project_manager=True,
        is_active=True,
        end_date__isnull=True,
    ).exists()


def can_designate_project_manager(user, project: Project | None) -> bool:
    """Who may designate, swap, or demote a Project Manager: Club System Admins or the owning Technical Team Admin."""
    if not user or not getattr(user, "is_authenticated", False) or project is None:
        return False
    if is_club_system_admin(user):
        return True
    if project.is_technical and project.org_unit_id is not None:
        return is_technical_team_admin(user, project.org_unit)
    return False


def can_manage_project_team(user, project: Project | None) -> bool:
    """Who may add/edit/remove scoped members of a project."""
    if not user or not getattr(user, "is_authenticated", False) or project is None:
        return False
    return can_designate_project_manager(user, project) or is_project_manager_of(user, project)


class ProjectPermission(BasePermission):
    def has_permission(self, request, view):
        if view.action == "create" and not work_access_for(request).can_create_project():
            self.message = _("Only club admins and unit leaders can create projects.")
            return False
        if view.action == "destroy" and not is_club_system_admin(request.user):
            self.message = _("Only club system administrators can delete projects.")
            return False
        return True

    def has_object_permission(self, request, view, project):
        if request.method in SAFE_METHODS:
            return True
        if view.action == "destroy":
            self.message = _("Only club system administrators can delete projects.")
            return is_club_system_admin(request.user)
        self.message = _("You cannot change this project.")
        return work_access_for(request).can_edit_project(project)


class IsProjectAdminOrManager(BasePermission):
    """
    Grants access to Club System Admins, the owning Technical Team Admin (isolated per team),
    OR the designated active Project Manager of the target project.
    """

    message = _("You must be an administrator or the designated project manager for this project.")

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if is_club_system_admin(user):
            return True
        project_pk = view.kwargs.get("pk")
        if project_pk is None:
            return False
        project = (
            Project.objects.select_related("org_unit", "parent_project")
            .filter(pk=project_pk)
            .first()
        )
        return can_manage_project_team(user, project)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if is_club_system_admin(user):
            return True
        project = obj if isinstance(obj, Project) else getattr(obj, "project", None)
        return can_manage_project_team(user, project)


class CanCreateProjects(BasePermission):
    """Club admins and the leaders who may create a project (`WorkAccess.can_create_project`)."""

    message = _("Only club admins and unit leaders can create projects.")

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated) and work_access_for(request).can_create_project()


class IsDraftOwnerOrSuperuser(BasePermission):
    """
    Grants access strictly to the owner of the target ProjectWizardDraft, while they may create projects
    (or Django Superusers, who may inspect/manage all drafts).
    """

    message = _("You can only open your own drafts.")

    def has_permission(self, request, view):
        return CanCreateProjects().has_permission(request, view)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not self.has_permission(request, view):
            return False
        if user.is_superuser:
            return True
        return getattr(obj, "created_by_id", None) == user.pk
