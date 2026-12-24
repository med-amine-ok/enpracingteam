"""
Who sees the leadership dashboard and the reports (decisions D-014, D-025 + Global RBAC Hardening):

- System Administrators and explicit Executive Bureau financial/oversight roles (`finance.view_all`)
  see the whole club dashboard and club-wide reports (`scope() == None`).
- Team Board Members (4A/4B/4C) see their OWN technical team's dashboard and team-scoped reports
  (`scope() == team_admin_unit_ids`). Never rival teams or Club departments.
- Club & Technical Department Heads see ONLY their own department dashboard (`scope() == led_unit_ids`),
  never club-wide reports.
- Option B confidentiality: `include_ranking_in_reports()` is True ONLY for Superusers, Ranking Governance (6E),
  Team Leads (4A), and Team Managers (4B). Group 4C Team Board and non-ranking viewers get `quality_mark=None`
  and `delivered_points=None` in reports!
"""

from apps.members.authorization import access_context_for
from apps.members.models import OrgUnit, RoleCapability

from .health import DEPARTMENT_TYPES


class ReportingAccess:
    def __init__(self, request):
        self.ctx = access_context_for(request)
        self._departments = None

    def sees_team(self) -> bool:
        """Club-wide dashboard & reports: System Administrators or explicit Executive Bureau oversight."""
        return self.ctx.is_system_admin or self.ctx.has_explicit_capability(RoleCapability.FINANCE_VIEW_ALL)

    def sees_reports(self) -> bool:
        """May generate weekly/monthly reports (club-wide for System Admins, team-scoped for Team Board)."""
        return self.sees_team() or self.ctx.is_team_board_member

    def led_departments(self):
        """The active departments the viewer operationally leads."""
        if self._departments is None:
            led = self.ctx.operational_led_unit_ids
            self._departments = list(
                OrgUnit.objects.filter(pk__in=led, type__in=DEPARTMENT_TYPES, is_active=True).order_by("name")
            )
        return self._departments

    def scope(self):
        """None: whole club; else unit IDs of the viewer's managed scope (team or department)."""
        if self.sees_team():
            return None
        if self.ctx.is_team_board_member:
            return set(self.ctx.team_admin_unit_ids)
        ids = set()
        for unit in self.led_departments():
            ids.update(unit.descendant_ids())
        return ids

    def sees_dashboard(self) -> bool:
        return self.sees_team() or self.ctx.is_team_board_member or bool(self.led_departments())

    def include_ranking_in_reports(self) -> bool:
        """Option B: only authorized ranking viewers see quality_mark & quality-weighted delivered_points."""
        return self.ctx.can_access_ranking


def reporting_access_for(request):
    access = getattr(request, "_reporting_access", None)
    if access is None:
        access = ReportingAccess(request)
        request._reporting_access = access
    return access
