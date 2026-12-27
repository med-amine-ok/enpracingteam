# apps/finance/access.py
"""
Who may do what with the club's money (decided with the user on 26/12/2026, "for now"; it replaces the
rights of decision D-011):

- the club admins see everything and manage the money (`can_manage`): the budgets, the expenses, the
  invoices and the sponsors;
- every active member of the Operations & Partnerships department (its head and its members) sees every
  budget and expense, and follows the sponsors, with their contacts;
- the member in charge of a sponsor (27/12/2026: it may be anybody) sees that sponsor and its contact, without the
  amounts, and changes nothing;
- the project managers see the budgets and the expenses of their units and of the units below, not the
  sponsors: the manager of an open project (its unit) and the Team Lead of a technical team (that team),
  whom the ERP also calls its project manager;
- nobody else opens Finance: not the leaders of the units, nor the treasurer and the other positions of the
  Executive Bureau, even with the capabilities `finance.manage_accounting` or `finance.view_all`.
"""

from django.db.models import Q

from apps.members.access import club_admins_filter
from apps.members.authorization import access_context_for
from apps.members.models import Member, Membership, OrgUnit
from apps.projects.models import Project, ProjectMember, ProjectStatus
from apps.purchasing.access import OPERATIONS_UNIT

from .models import Sponsorship

TEAM_LEAD_ROLE = "team-lead"
OPEN_PROJECTS = (ProjectStatus.PLANNED, ProjectStatus.ACTIVE)


def operations_members():
    """Active memberships in the Operations & Partnerships department, whatever the role."""
    return Q(end_date__isnull=True, org_unit__is_active=True, org_unit__code=OPERATIONS_UNIT)


def team_leads():
    """Active memberships of the Team Leads of the technical teams."""
    return Q(end_date__isnull=True, org_unit__is_active=True, role__code=TEAM_LEAD_ROLE)


def told_when_exceeded(budget):
    """Who hears that `budget` is exceeded, among those who see it: the club admins, the leaders of Operations
    and the project managers of its unit or of a unit above."""
    units, unit = set(), budget.org_unit
    while unit is not None and unit.pk not in units:
        units.add(unit.pk)
        unit = unit.parent
    leaders = Membership.objects.filter(operations_members(), role__is_leadership=True).values("member_id")
    leads = Membership.objects.filter(
        team_leads(), Q(org_unit_id__in=units) | Q(org_unit__is_team_board=True, org_unit__parent_id__in=units)
    ).values("member_id")
    projects = Project.objects.filter(org_unit_id__in=units, status__in=OPEN_PROJECTS)
    managers = projects.filter(project_manager__isnull=False).values("project_manager_id")
    rows = ProjectMember.objects.filter(
        project__in=projects, member__isnull=False, is_project_manager=True, is_active=True, end_date__isnull=True
    ).values("member_id")
    admins = Member.objects.filter(club_admins_filter()).values("pk")
    return Member.objects.filter(
        Q(pk__in=leaders) | Q(pk__in=leads) | Q(pk__in=managers) | Q(pk__in=rows) | Q(pk__in=admins), is_active=True
    )


class FinanceAccess:
    """Per-request answers to "may this viewer…?" about budgets, expenses, and sponsors,
    backed by centralized `AccessContext`. `who` is the request, or a member."""

    def __init__(self, who):
        self.ctx = access_context_for(who)
        self.viewer = self.ctx.user
        self.is_admin = self.ctx.is_system_admin
        self._is_operations = None
        self._project_units = None
        self._unit_ids = None
        self._in_charge = None

    @property
    def is_operations(self):
        if self._is_operations is None:
            self._is_operations = bool(
                self.ctx.is_authenticated
                and Membership.objects.filter(operations_members(), member=self.viewer).exists()
            )
        return self._is_operations

    @property
    def project_units(self):
        """The units (None: no unit) of the open projects the viewer manages, and the teams they lead."""
        if self._project_units is None:
            self._project_units = set()
            if self.ctx.is_authenticated:
                self._project_units.update(
                    Project.objects.filter(pk__in=self.ctx.managed_project_ids, status__in=OPEN_PROJECTS)
                    .values_list("org_unit_id", flat=True)
                )
                led = Membership.objects.filter(team_leads(), member=self.viewer).values_list("org_unit_id", flat=True)
                self._project_units.update(self.ctx.owning_technical_team_id(unit_id) for unit_id in led)
        return self._project_units

    @property
    def unit_ids(self):
        """The units whose budgets a project manager sees: their projects' or their team's, and below."""
        if self._unit_ids is None:
            self._unit_ids = set()
            for unit in OrgUnit.objects.filter(pk__in=self.project_units - {None}, is_active=True):
                self._unit_ids.update(unit.descendant_ids())
        return self._unit_ids

    def can_open(self):
        """Finance is in the viewer's menu."""
        return self.can_see_all() or bool(self.project_units) or self.is_in_charge

    # --- Budgets and expenses ---

    def can_manage(self):
        """Set budgets, enter/change/void manual expenses, impute order expenses, record supplier invoices."""
        return self.is_admin

    def can_see_all(self):
        return self.is_admin or self.is_operations

    def can_see_budgets(self):
        return self.can_see_all() or bool(self.unit_ids)

    def visible_budgets(self, budgets, prefix=""):
        """`budgets` (or objects behind `prefix`, e.g. 'budget__') the viewer sees."""
        if self.can_see_all():
            return budgets
        return budgets.filter(**{f"{prefix}org_unit_id__in": self.unit_ids})

    # --- Sponsors ---

    @property
    def is_in_charge(self):
        """Of one sponsor at least."""
        if self._in_charge is None:
            self._in_charge = bool(
                self.ctx.is_authenticated and Sponsorship.objects.filter(managed_by=self.viewer).exists()
            )
        return self._in_charge

    def can_manage_sponsors(self):
        """See all of them with their amounts and contacts, add, change and remove them, fill the packs, export."""
        return self.is_admin or self.is_operations

    def can_see_sponsors(self):
        return self.can_manage_sponsors() or self.is_in_charge


def finance_access_for(request):
    """FinanceAccess cached on the request object (one per request)."""
    access = getattr(request, "_finance_access", None)
    if access is None:
        access = FinanceAccess(request)
        request._finance_access = access
    return access
