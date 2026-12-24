"""
Who may do what with warnings and exclusions (decision D-018, charter art. 27-28 + Global RBAC Hardening):

- System Administrators (`sees_all()`) have club-wide disciplinary authority (reports, warnings, cancellations,
  council records, immediate exclusions, confirm/abandon exclusions).
- Decision 1 + SEC-C03: Auto-synced `executive-bureau-member` and `team-manager` NEVER grant club-wide `sees_all()`.
  Instead, Club Dept Heads, Technical Dept Heads, Team Board Members (including Team Lead & Team Manager),
  and open-project Project Managers operate strictly within their own `operational_led_unit_ids` / managed
  projects (never rival teams, never unrelated Club departments, never themselves).
- Shared-member isolation (SEC-H16): when a `Report` or `MemberWarning` carries an explicit `org_unit` or
  `project`, only leaders of that scope (or System Admins) see it.
"""

from django.db.models import Q

from apps.members.authorization import access_context_for
from apps.members.models import Membership
from apps.projects.models import Project, ProjectMember, ProjectStatus

OPEN_PROJECTS = (ProjectStatus.PLANNED, ProjectStatus.ACTIVE)


class DisciplineAccess:
    def __init__(self, request):
        self.ctx = access_context_for(request)
        self.viewer = self.ctx.user
        self.is_admin = self.ctx.is_system_admin
        self._led = None
        self._managed_projects = None
        self._managed_project_org_subtrees = None
        self._led_team_roots = None
        self._managed = None

    def is_viewer(self, member_id):
        return self.ctx.is_authenticated and member_id == self.viewer.pk

    def sees_all(self):
        """Club-wide disciplinary authority: System Administrators and explicit Executive Bureau officers
        (NEVER auto-synced `executive-bureau-member`, NEVER `treasurer`, NEVER `team-manager`)."""
        return self.is_admin or self.ctx.is_explicit_bureau_officer

    def led_unit_ids(self):
        """Units operationally led by the viewer (Club Dept Head -> own dept only; Tech Dept Head -> own dept;
        Team Board -> own full TECHNICAL_TEAM subtree; never `executive-bureau-member`)."""
        return set(self.ctx.operational_led_unit_ids)

    def managed_project_ids(self):
        if self._managed_projects is None:
            if not self.ctx.is_authenticated:
                self._managed_projects = set()
            else:
                self._managed_projects = set(
                    Project.objects.filter(
                        Q(project_manager=self.viewer) | Q(parent_project__project_manager=self.viewer),
                        status__in=OPEN_PROJECTS,
                    ).values_list("pk", flat=True)
                )
        return self._managed_projects

    def led_member_ids(self):
        """Active members of the units the viewer operationally leads."""
        if self._led is None:
            led = self.led_unit_ids() if self.ctx.is_authenticated else set()
            self._led = set(
                Membership.objects.filter(
                    end_date__isnull=True, org_unit_id__in=led, member__is_active=True
                ).values_list("member_id", flat=True)
            ) if led else set()
        return self._led

    def managed_member_ids(self):
        """Active members of open projects (and child Parts) managed by the viewer."""
        if self._managed is None:
            proj_ids = self.managed_project_ids()
            self._managed = set(
                ProjectMember.objects.filter(
                    project_id__in=proj_ids, is_active=True, member__is_active=True
                ).values_list("member_id", flat=True)
            ) if proj_ids else set()
        return self._managed

    def scope_org_unit_for(self, member):
        """Best matching OrgUnit shared between caller's led units and target member (for scoping incidents)."""
        led = self.led_unit_ids()
        if not led:
            return None
        membership = (
            Membership.objects.filter(member=member, end_date__isnull=True, org_unit_id__in=led)
            .select_related("org_unit")
            .first()
        )
        return membership.org_unit if membership else None

    def can_report(self, member):
        return not self.is_viewer(member.pk) and (
            self.sees_all() or member.pk in self.led_member_ids() or member.pk in self.managed_member_ids()
        )

    def can_issue(self, member):
        return not self.is_viewer(member.pk) and (
            self.sees_all() or member.pk in self.led_member_ids() or member.pk in self.managed_member_ids()
        )

    def follows(self, member_id):
        """Sees the member's warnings and reports (not the member themself)."""
        return self.sees_all() or member_id in self.led_member_ids() or member_id in self.managed_member_ids()

    def managed_project_org_subtree_ids(self):
        """OrgUnit subtrees of open projects managed by the viewer (for PM <-> Dept Head coordination
        within the same team without leaking across rival teams or unrelated club departments)."""
        if self._managed_project_org_subtrees is None:
            proj_ids = self.managed_project_ids()
            if not proj_ids:
                self._managed_project_org_subtrees = set()
            else:
                unit_ids = set(
                    Project.objects.filter(pk__in=proj_ids, org_unit__isnull=False)
                    .values_list("org_unit_id", flat=True)
                )
                expanded = set()
                for uid in unit_ids:
                    expanded |= self.ctx.subtree_ids(uid)
                self._managed_project_org_subtrees = expanded
        return self._managed_project_org_subtrees

    def led_with_owning_team_ids(self):
        """Led units plus each technical department's owning TECHNICAL_TEAM root (never Club ROOT/GOVERNING_BODY),
        so a technical department head can see project-scoped warnings on their department's members within
        their own team while staying isolated from rival teams and Club departments (SEC-H16)."""
        if self._led_team_roots is None:
            led = self.led_unit_ids()
            expanded = set(led)
            for uid in led:
                tid = self.ctx.owning_technical_team_id(uid)
                if tid is not None:
                    expanded.add(tid)
            self._led_team_roots = expanded
        return self._led_team_roots

    def handles(self, report):
        """Gives a warning from the report, or dismisses it: the authority over the member & scope."""
        if self.sees_all():
            return not self.is_viewer(report.member_id)
        if not self.can_issue(report.member):
            return False
        led = self.led_unit_ids()
        proj_ids = self.managed_project_ids()
        if report.project_id is not None:
            if report.project_id in proj_ids:
                return True
            if report.org_unit_id is not None and report.org_unit_id in led:
                return True
            if report.org_unit_id is None and report.project.org_unit_id in self.led_with_owning_team_ids():
                return True
            return False
        if report.org_unit_id is not None:
            if report.org_unit_id in led:
                return True
            if report.org_unit_id in self.managed_project_org_subtree_ids() and report.member_id in self.managed_member_ids():
                return True
            return False
        return True

    def _scope_filter(self):
        led = self.led_unit_ids()
        led_and_teams = self.led_with_owning_team_ids()
        proj_ids = self.managed_project_ids()
        pm_subtrees = self.managed_project_org_subtree_ids()
        q = Q(org_unit__isnull=True, project__isnull=True)
        if led:
            q |= Q(org_unit_id__in=led)
            q |= Q(org_unit__isnull=True, project__org_unit_id__in=led_and_teams)
        if proj_ids:
            q |= Q(project_id__in=proj_ids)
        if pm_subtrees:
            q |= Q(project__isnull=True, org_unit_id__in=pm_subtrees)
        return q

    def warnings_seen(self, warnings):
        if self.sees_all():
            return warnings
        followed = (self.led_member_ids() | self.managed_member_ids()) - {self.viewer.pk}
        return warnings.filter(
            Q(member=self.viewer)
            | Q(issued_by=self.viewer)
            | (Q(member_id__in=followed) & self._scope_filter())
        )

    def reports_seen(self, reports):
        if self.sees_all():
            return reports
        followed = (self.led_member_ids() | self.managed_member_ids()) - {self.viewer.pk}
        return reports.filter(
            Q(reported_by=self.viewer)
            | (Q(member_id__in=followed) & self._scope_filter())
        ).exclude(member=self.viewer)

    def can_record_council(self, warning):
        return self.sees_all() or self.is_viewer(warning.issued_by_id)


def discipline_access_for(request):
    access = getattr(request, "_discipline_access", None)
    if access is None:
        access = DisciplineAccess(request)
        request._discipline_access = access
    return access
