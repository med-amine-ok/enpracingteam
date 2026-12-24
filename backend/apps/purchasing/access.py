# apps/purchasing/access.py
"""
Who may do what with purchases (knowledge base: PROJECTS/ERP/purchasing_design.md + Global RBAC Hardening):

- "Operations" = active holders of `RoleCapability.PROCUREMENT_FULFILL` / `RoleCapability.PROCUREMENT_APPROVE_OPERATIONS`
  (Head of Operations & Partnerships + Logistics Coordinators).
- Member/leader unit ancestry stops before Club ROOT & Governing Body so unit membership never leaks across
  unrelated departments.
- Two approvals before ordering with Segregation of Duties (SEC-H09):
  1. Leader approval (`A_VALIDER_CHEF`): leader of the unit, PM of the subsystem's project, or System Admin.
  2. Operations approval (`A_VALIDER_OPERATIONS`): Operations Head (NEVER on their own request! SEC-H09) or System Admin.
"""

from django.db.models import Q

from apps.members.authorization import access_context_for
from apps.members.models import Membership, OrgUnit, OrgUnitType, RoleCapability
from apps.projects.access import work_access_for

from .models import PurchaseStatus

# Code of the Operations & Partnerships department (seed_org_units: a code never changes).
OPERATIONS_UNIT = "dept-operations"
# Role code of its logistics coordinators (seed_roles: a code never changes).
LOGISTICS_ROLE = "logistics-coordinator"

STATUS = PurchaseStatus
AWAITING_APPROVAL = (STATUS.A_VALIDER_CHEF, STATUS.A_VALIDER_OPERATIONS)
BEFORE_ORDER = (*AWAITING_APPROVAL, STATUS.A_COMMANDER)
OPEN = (*BEFORE_ORDER, STATUS.EN_COMMANDE)


def operations_staff(prefix=""):
    """Active memberships (behind `prefix`) granting procurement fulfillment or operations approval."""
    active = Q(**{f"{prefix}end_date__isnull": True, f"{prefix}org_unit__is_active": True})
    by_cap = (
        Q(**{f"{prefix}role__capabilities__contains": [RoleCapability.PROCUREMENT_FULFILL]})
        | Q(**{f"{prefix}role__capabilities__contains": [RoleCapability.PROCUREMENT_APPROVE_OPERATIONS]})
    )
    in_department = Q(**{f"{prefix}org_unit__code": OPERATIONS_UNIT}) & (
        Q(**{f"{prefix}role__is_leadership": True}) | Q(**{f"{prefix}role__code": LOGISTICS_ROLE})
    )
    return active & (by_cap | in_department)


class PurchasingAccess:
    """Per-request answers to "may this viewer…?" about purchases, backed by centralized `AccessContext`."""

    def __init__(self, request):
        self.ctx = access_context_for(request)
        self.work = work_access_for(request)
        self.viewer = self.ctx.user
        self.is_admin = self.ctx.is_system_admin
        self._operations = None
        self._member_unit_ids = None
        self._led_ancestor_ids = None

    # --- Who the viewer is ---

    def _operations_roles(self):
        """(is Operations' staff, heads Operations / approves Step 2)."""
        if self._operations is None:
            if not self.ctx.is_authenticated:
                self._operations = (False, False)
            else:
                has_fulfill = self.ctx.has_explicit_capability(RoleCapability.PROCUREMENT_FULFILL)
                has_approve = self.ctx.has_explicit_capability(RoleCapability.PROCUREMENT_APPROVE_OPERATIONS)
                if not (has_fulfill and has_approve):
                    roles = list(
                        Membership.objects.filter(operations_staff(), member=self.viewer).values_list(
                            "role__is_leadership", flat=True
                        )
                    )
                    has_fulfill = has_fulfill or bool(roles)
                    has_approve = has_approve or any(roles)
                self._operations = (has_fulfill or has_approve, has_approve)
        return self._operations

    @property
    def is_operations(self):
        return self._operations_roles()[0]

    @property
    def is_operations_head(self):
        return self._operations_roles()[1]

    @property
    def member_unit_ids(self):
        """Direct units + owning TECHNICAL_TEAM (stops before Club ROOT / GOVERNING_BODY)."""
        if self._member_unit_ids is None:
            self._member_unit_ids = set(self.ctx.direct_unit_ids)
            for uid in list(self.ctx.direct_unit_ids):
                team_id = self.ctx.owning_technical_team_id(uid)
                if team_id is not None:
                    self._member_unit_ids.add(team_id)
        return self._member_unit_ids

    @property
    def led_unit_ancestor_ids(self):
        """Operationally led units + owning TECHNICAL_TEAM (stops before Club ROOT / GOVERNING_BODY)."""
        if self._led_ancestor_ids is None:
            self._led_ancestor_ids = set(self.ctx.operational_led_unit_ids)
            for uid in list(self.ctx.operational_led_unit_ids):
                team_id = self.ctx.owning_technical_team_id(uid)
                if team_id is not None:
                    self._led_ancestor_ids.add(team_id)
        return self._led_ancestor_ids

    def is_author(self, purchase):
        return self.ctx.is_authenticated and purchase.requested_by_id == self.viewer.pk

    # --- Seeing ---

    def can_manage(self):
        """Order, receive, keep the suppliers and the shipping addresses up to date."""
        return self.is_admin or self.is_operations

    def can_see_supplier_contacts(self):
        return self.can_manage() or bool(self.work.led_unit_ids)

    def can_see_shipping_addresses(self):
        return self.can_manage()

    # --- Asking ---

    def can_request_for(self, unit, subsystem=None):
        if self.can_manage():
            return True
        if unit is not None and unit.type in (OrgUnitType.ROOT, OrgUnitType.GOVERNING_BODY):
            return False
        if subsystem is not None:
            return (
                self.work.is_involved(subsystem.project)
                or self.work.leads(subsystem.org_unit_id)
                or subsystem.project.org_unit_id in self.led_unit_ancestor_ids
            )
        return unit.pk in self.member_unit_ids or self.work.leads(unit.pk)

    # --- Approving (the rights; the view checks the step first) ---

    def approves_as_leader(self, purchase):
        if self.is_admin or (purchase.org_unit_id is not None and self.work.leads(purchase.org_unit_id)):
            return True
        return purchase.subsystem_id is not None and self.work.manages(purchase.subsystem.project)

    def approves_as_operations(self, purchase):
        if self.is_admin:
            return True
        # SEC-H09 Segregation of Duties: Operations Head cannot final-approve their own purchase request.
        if self.is_operations_head and not self.is_author(purchase):
            return True
        return False

    def can_approve(self, purchase):
        """Approve or refuse the step the request awaits."""
        if purchase.status == STATUS.A_VALIDER_CHEF:
            return self.approves_as_leader(purchase)
        if purchase.status == STATUS.A_VALIDER_OPERATIONS:
            return self.approves_as_operations(purchase)
        return False

    def approvable(self, purchases):
        """`purchases` (a queryset) narrowed to the ones awaiting this viewer's approval."""
        if self.is_admin:
            return purchases.filter(status__in=AWAITING_APPROVAL)
        awaited = Q(status=STATUS.A_VALIDER_CHEF) & (
            Q(org_unit_id__in=self.work.led_unit_ids)
            | Q(subsystem__project__project_manager=self.viewer)
            | Q(subsystem__project__parent_project__project_manager=self.viewer)
        )
        if self.is_operations_head:
            awaited |= Q(status=STATUS.A_VALIDER_OPERATIONS) & ~Q(requested_by=self.viewer)
        return purchases.filter(awaited)

    # --- Changing, cancelling ---

    def can_edit(self, purchase):
        return purchase.status == STATUS.A_VALIDER_CHEF and (self.is_author(purchase) or self.approves_as_leader(purchase))

    def can_cancel(self, purchase):
        if purchase.status in BEFORE_ORDER and self.is_author(purchase):
            return True
        return purchase.status in OPEN and self.can_manage() and not parts_arrived(purchase)

    # --- Ordering, receiving ---

    def can_order(self, purchase):
        return purchase.status == STATUS.A_COMMANDER and self.can_manage()

    def can_manage_order(self, purchase):
        """Change the order, receive parts, cancel the order (the request goes back to "to order") or close
        it with what arrived."""
        return purchase.status == STATUS.EN_COMMANDE and self.can_manage()

    def can_cancel_order(self, purchase):
        """Only while none of its parts has arrived."""
        return self.can_manage_order(purchase) and not parts_arrived(purchase)

    def can_close_order(self, purchase):
        """Deliver it with the parts that arrived, once some did (the rest will not come)."""
        return self.can_manage_order(purchase) and parts_arrived(purchase)


def parts_arrived(purchase):
    """Some parts of the request's order in progress are already in stock (its orders may be prefetched)."""
    return any(order.status == STATUS.EN_COMMANDE and order.quantity_received > 0 for order in purchase.orders.all())


def purchasing_access_for(request):
    """PurchasingAccess cached on the request object (one per request)."""
    access = getattr(request, "_purchasing_access", None)
    if access is None:
        access = PurchasingAccess(request)
        request._purchasing_access = access
    return access
