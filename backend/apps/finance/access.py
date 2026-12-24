# apps/finance/access.py
"""
Who may do what with the club's money (decision D-011 + Global RBAC Hardening):

- Finance managers (`can_manage`): System Administrators and active holders of
  `RoleCapability.FINANCE_MANAGE_ACCOUNTING` (Treasurer).
- Global finance viewers (`can_see_all`): Finance managers, explicit Executive Bureau financial oversight
  positions (`RoleCapability.FINANCE_VIEW_ALL`), and Operations staff (`RoleCapability.PROCUREMENT_FULFILL`
  / `RoleCapability.SPONSORSHIP_MANAGE`).
  SEC-C03 fix: Auto-synced `executive-bureau-member` NEVER grants `is_bureau` or `can_see_all()`!
- Scoped budget viewers (`unit_ids`): Department Heads and Team Board Members see budgets & expenses
  ONLY for their own `operational_led_unit_ids` and open projects they manage (and descendants).
- Regular Members see ZERO finance budgets, expenses, sponsors, or procurement budget plans.
- Sponsors: Operations & System Admins manage & see contacts; Treasurer & explicit `finance.view_all`
  see sponsors & totals.
"""

from django.db.models import Q

from apps.members.access import bureau_positions
from apps.members.authorization import access_context_for
from apps.members.models import Membership, OrgUnit, RoleCapability
from apps.projects.models import Project, ProjectStatus
from apps.purchasing.access import operations_staff

BUREAU_UNIT = "executive-bureau"
TREASURER_ROLE = "treasurer"
OPEN_PROJECTS = (ProjectStatus.PLANNED, ProjectStatus.ACTIVE)


def treasurers(prefix=""):
    """Active memberships (behind `prefix`) granting finance accounting management."""
    active = Q(**{f"{prefix}end_date__isnull": True, f"{prefix}org_unit__is_active": True})
    return active & (
        Q(**{f"{prefix}role__capabilities__contains": [RoleCapability.FINANCE_MANAGE_ACCOUNTING]})
        | Q(**{f"{prefix}role__code": TREASURER_ROLE})
    )


class FinanceAccess:
    """Per-request answers to "may this viewer…?" about budgets, expenses, and sponsors,
    backed by centralized `AccessContext`."""

    def __init__(self, request):
        self.ctx = access_context_for(request)
        self.viewer = self.ctx.user
        self.is_admin = self.ctx.is_system_admin
        self._roles = None
        self._unit_ids = None

    def _memberships(self):
        """(treasurer, explicit bureau finance oversight, Operations staff)."""
        if self._roles is None:
            if not self.ctx.is_authenticated:
                self._roles = (False, False, False)
            else:
                is_treas = self.ctx.has_explicit_capability(RoleCapability.FINANCE_MANAGE_ACCOUNTING)
                is_fin_view = self.ctx.has_explicit_capability(RoleCapability.FINANCE_VIEW_ALL)
                is_ops = (
                    self.ctx.has_explicit_capability(RoleCapability.PROCUREMENT_FULFILL)
                    or self.ctx.has_explicit_capability(RoleCapability.SPONSORSHIP_MANAGE)
                )
                if not (is_treas and is_fin_view and is_ops):
                    mine = Membership.objects.filter(member=self.viewer)
                    is_treas = is_treas or mine.filter(treasurers()).exists()
                    # SEC-C03: ONLY explicit bureau officer seats, NEVER auto-synced `executive-bureau-member`.
                    is_fin_view = is_fin_view or mine.filter(bureau_positions()).exists()
                    is_ops = is_ops or mine.filter(operations_staff()).exists()
                self._roles = (is_treas, is_fin_view, is_ops)
        return self._roles

    @property
    def is_treasurer(self):
        return self._memberships()[0]

    @property
    def is_bureau(self):
        """Explicit Executive Bureau officer position (never auto-synced `executive-bureau-member`)."""
        return self._memberships()[1]

    @property
    def is_operations(self):
        return self._memberships()[2]

    @property
    def unit_ids(self):
        """Units whose budgets a scoped leader sees: `operational_led_unit_ids` plus open projects managed."""
        if self._unit_ids is None:
            self._unit_ids = set(self.ctx.operational_led_unit_ids)
            if self.ctx.is_authenticated:
                managed = Project.objects.filter(
                    project_manager=self.viewer, status__in=OPEN_PROJECTS
                ).values_list("org_unit_id", flat=True)
                for unit in OrgUnit.objects.filter(pk__in=list(managed), is_active=True):
                    self._unit_ids.update(unit.descendant_ids())
        return self._unit_ids

    # --- Budgets and expenses ---

    def can_manage(self):
        """Set budgets, enter/change/void manual expenses, impute order expenses, record supplier invoices."""
        return self.is_admin or self.is_treasurer

    def can_see_all(self):
        return self.can_manage() or self.is_bureau or self.is_operations

    def can_see_budgets(self):
        return self.can_see_all() or bool(self.unit_ids)

    def visible_budgets(self, budgets, prefix=""):
        """`budgets` (or objects behind `prefix`, e.g. 'budget__') the viewer sees."""
        if self.can_see_all():
            return budgets
        return budgets.filter(**{f"{prefix}org_unit_id__in": self.unit_ids})

    # --- Sponsors ---

    def can_manage_sponsors(self):
        """Add, follow and remove sponsors, and see their contacts."""
        return self.is_admin or self.is_operations

    def can_see_sponsors(self):
        return self.can_manage_sponsors() or self.is_bureau or self.is_treasurer


def finance_access_for(request):
    """FinanceAccess cached on the request object (one per request)."""
    access = getattr(request, "_finance_access", None)
    if access is None:
        access = FinanceAccess(request)
        request._finance_access = access
    return access
