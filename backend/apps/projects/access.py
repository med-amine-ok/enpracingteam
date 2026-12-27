# apps/projects/access.py
"""
Who may do what on projects and subsystems. Single place for these rules (as
apps/members/access.py for members), used by the API, so they can be changed in one spot.

Every logged-in member sees every project and subsystem: the work of the team is shared.
(Personal contact details stay protected by apps/members/access.py.)

- Club admins (superusers, the "Admins" group, the Board of Directors and the Team Manager: decision D-025)
  may do everything.
- To "lead" a unit is to hold an active leadership role in it; it covers the units below it
  (the Formula Student team leaders lead every Formula Student department).
- Projects: created by club admins (the Board of Directors and the Team Manager, decision D-025), who name
  their manager (charter art. 2 and 6), and by leaders for a unit they lead (testers' feedback, 2026-12);
  their details (name, description, status, dates, departments involved) are edited by admins, the project
  manager and the leaders of its unit. Changing the owning unit or the manager: admins only.
- A project lists the departments taking part; the head of one of them, or of a department under the
  project's unit (the FS team's), is involved in it.
- Subsystems: their status is edited by admins, the project manager and the leaders of the
  subsystem's unit. Lifecycle steps are ticked by those people and the members assigned to the
  subsystem; a step that requires validation ("Validation par le chef") only by admins and the
  leaders of the unit, and the steps after it wait for that validation.
- The work itself (work orders, deliverables): apps/task_management/access.py.
"""

from django.db.models import Q

from apps.members.access import BUREAU_MEMBER_ROLE, is_club_admin, is_club_system_admin, is_technical_team_admin
from apps.members.authorization import AccessContext
from apps.members.models import Membership, OrgUnit
from apps.subsystems.models import MemberSubsystem, Subsystem

from .models import Project, ProjectMember


class WorkAccess:
    """Per-request answers to "may this viewer…?" about projects and subsystems.

    Delegates identity, scope, and team-board resolution to the centralized `AccessContext`
    so `executive-bureau-member`, `dept-projet` technical-team boundaries, and `fs-team-board`
    subtrees behave identically across the entire ERP.
    """

    def __init__(self, viewer):
        self.viewer = viewer
        self.ctx = AccessContext(viewer)
        self.authenticated = self.ctx.is_authenticated
        self.is_admin = self.ctx.is_system_admin
        self._above_led = None
        self._project_ids = None
        self._subsystem_ids = None

    # --- What the viewer leads, belongs to, works on ---

    @property
    def led_unit_ids(self):
        """Units operationally led/administered by the viewer (Club Dept + Poles, Tech Dept,
        and Full Technical Team Subtrees for Team Board), strictly excluding `executive-bureau-member`."""
        return self.ctx.operational_led_unit_ids

    @property
    def own_led_unit_ids(self):
        """Alias of `led_unit_ids` (never includes auto-synced `executive-bureau-member`)."""
        return self.ctx.operational_led_unit_ids

    @property
    def above_led_unit_ids(self):
        """Owning `TECHNICAL_TEAM` root(s) above technical departments led by the viewer.
        Stops strictly at `TECHNICAL_TEAM` (never climbs into `dept-projet` or Club ROOT)."""
        if self._above_led is None:
            self._above_led = set()
            for uid in self.ctx.tech_headed_unit_ids:
                team_id = self.ctx.owning_technical_team_id(uid)
                if team_id is not None:
                    self._above_led.add(team_id)
        return self._above_led

    @property
    def subsystem_ids(self):
        """Subsystems the viewer is currently assigned to."""
        if self._subsystem_ids is None:
            self._subsystem_ids = set()
            if self.authenticated:
                self._subsystem_ids = set(
                    MemberSubsystem.objects.filter(member=self.viewer, end_date__isnull=True).values_list(
                        "subsystem_id", flat=True
                    )
                )
        return self._subsystem_ids

    @property
    def project_ids(self):
        """Projects the viewer works on: their team, the ones they manage, those of their subsystems."""
        if self._project_ids is None:
            self._project_ids = set()
            if self.authenticated:
                self._project_ids |= set(
                    ProjectMember.objects.filter(member=self.viewer, is_active=True, end_date__isnull=True)
                    .values_list("project_id", flat=True)
                )
                self._project_ids |= set(
                    Project.objects.filter(project_manager=self.viewer).values_list("pk", flat=True)
                )
                # Projects with a subsystem they are assigned to, or owned by a unit they lead.
                self._project_ids |= set(
                    Subsystem.objects.filter(Q(pk__in=self.subsystem_ids) | Q(org_unit_id__in=self.led_unit_ids))
                    .values_list("project_id", flat=True)
                )
                # Projects their department takes part in, or of a unit above the one they lead.
                if self.own_led_unit_ids:
                    self._project_ids |= set(
                        Project.objects.filter(
                            Q(departments__in=self.own_led_unit_ids)
                            | Q(department_participations__org_unit_id__in=self.own_led_unit_ids)
                            | Q(org_unit_id__in=self.above_led_unit_ids)
                        ).values_list("pk", flat=True)
                    )
                # Program containment: members working on a Part also belong to its parent Program.
                if self._project_ids:
                    self._project_ids |= set(
                        Project.objects.filter(
                            pk__in=self._project_ids,
                            parent_project_id__isnull=False,
                        ).values_list("parent_project_id", flat=True)
                    )
        return self._project_ids

    def leads(self, unit_id):
        return unit_id in self.led_unit_ids

    def is_viewer(self, member_id):
        return self.authenticated and member_id == self.viewer.pk

    # --- Projects ---

    def can_create_project(self):
        """System Admins, Club Dept Heads (for Club projects), and Team Board Members (for Parts)."""
        return self.is_admin or bool(self.ctx.club_headed_unit_ids) or bool(self.ctx.team_admin_root_ids)

    def project_unit_ids(self):
        """The units the viewer may create a project for: any active one for a System Admin,
        own Club units for Club Dept Heads, and own `TECHNICAL_TEAM` root for Team Board Members."""
        units = OrgUnit.objects.filter(is_active=True)
        if not self.is_admin:
            allowed = self.ctx.club_headed_unit_ids | self.ctx.team_admin_root_ids
            units = units.filter(pk__in=allowed)
        return set(units.values_list("pk", flat=True))

    def manages(self, project):
        if self.is_viewer(project.project_manager_id):
            return True
        # Parent Program PM has oversight over its child Parts (aligned with BOM permissions),
        # while a Part PM never gains authority over the parent Program or sibling Parts.
        if project.parent_project_id is not None:
            parent = project.parent_project
            if parent is not None and self.is_viewer(parent.project_manager_id):
                return True
        return False

    def can_edit_project(self, project):
        return self.is_admin or self.manages(project) or self.leads(project.org_unit_id)

    def can_delete_project(self, project):
        return is_club_system_admin(self.viewer)

    def can_manage_team(self, project):
        if is_club_system_admin(self.viewer) or self.manages(project):
            return True
        if project.is_technical and project.org_unit_id is not None:
            return is_technical_team_admin(self.viewer, project.org_unit)
        return False

    def leads_department(self, project):
        """Heads one of the departments taking part in the project, or a department of the project's unit."""
        if project.org_unit_id in self.above_led_unit_ids:
            return True
        if any(self.leads(unit.pk) for unit in project.departments.all()):
            return True
        return any(self.leads(pd.org_unit_id) for pd in project.department_participations.all())

    def is_involved(self, project):
        return (
            self.can_edit_project(project)
            or project.pk in self.project_ids
            or self.leads(project.org_unit_id)
            or self.leads_department(project)
        )

    # --- Subsystems and lifecycle ---

    def can_edit_subsystem(self, subsystem):
        return self.can_edit_project(subsystem.project) or self.leads(subsystem.org_unit_id)

    def can_validate(self, subsystem):
        return self.is_admin or self.leads(subsystem.org_unit_id)

    def can_tick_step(self, subsystem, step):
        if step.requires_validation:
            return self.can_validate(subsystem)
        return self.can_edit_subsystem(subsystem) or subsystem.pk in self.subsystem_ids


def work_access_for(request):
    """WorkAccess cached on the request object (distinct attr prevents collision with task_management)."""
    access = getattr(request, "_projects_work_access", None)
    if access is None:
        access = WorkAccess(getattr(request, "user", None))
        request._projects_work_access = access
    return access
