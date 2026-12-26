# apps/inventory/access.py
"""
Who may do what with the stock (knowledge base: PROJECTS/ERP/stock_design.md + Global RBAC Hardening).

Every logged-in member sees the stock: its lines, their places, their history.
Every active member takes parts out and puts them back, in their own name only (decided on 26/12/2026): never for
someone else, dated of the moment, and no more put back than they still have. Not the alumni nor those on leave.
Stock managers = System Administrators and active holders of `RoleCapability.INVENTORY_MANAGE`
(Operations staff + Manufacturing & Workshop Lead).
"""

from django.db.models import Q

from apps.members.authorization import access_context_for
from apps.members.models import Membership, RoleCapability
from apps.purchasing.access import operations_staff

# Role code of the Manufacturing & Workshop Lead (seed_roles: a code never changes).
WORKSHOP_ROLE = "manufacturing-workshop-lead"


def stock_managers(prefix=""):
    """Active memberships (behind `prefix`) granting stock management capability."""
    active = Q(**{f"{prefix}end_date__isnull": True, f"{prefix}org_unit__is_active": True})
    by_cap = active & Q(**{f"{prefix}role__capabilities__contains": [RoleCapability.INVENTORY_MANAGE]})
    return by_cap | operations_staff(prefix) | (active & Q(**{f"{prefix}role__code": WORKSHOP_ROLE}))


class StockAccess:
    """Per-request answers to "may this viewer…?" about the stock, backed by centralized `AccessContext`."""

    def __init__(self, request):
        self.ctx = access_context_for(request)
        self.viewer = self.ctx.user
        self.authenticated = self.ctx.is_authenticated
        self.is_admin = self.ctx.is_system_admin
        self._manager = None

    @property
    def is_manager(self):
        if self._manager is None:
            self._manager = self.authenticated and (
                self.ctx.has_explicit_capability(RoleCapability.INVENTORY_MANAGE)
                or self.ctx.has_explicit_capability(RoleCapability.PROCUREMENT_FULFILL)
                or Membership.objects.filter(stock_managers(), member=self.viewer).exists()
            )
        return self._manager

    def can_manage(self):
        """Create lines, change places and thresholds, record entries, exits for anyone and counts."""
        return self.is_admin or self.is_manager

    def can_take(self):
        """Take parts out, and put them back: for anyone as a manager, else in one's own name."""
        return self.ctx.is_operational or self.can_manage()


def stock_access_for(request):
    """StockAccess cached on the request object (one per request)."""
    access = getattr(request, "_stock_access", None)
    if access is None:
        access = StockAccess(request)
        request._stock_access = access
    return access
