"""
Who may do what in the workshop (decision D-016 + Global RBAC Hardening):

- Every member sees equipment, reservations, certifications, and maintenance (cost restricted to managers);
  reserves free slots and requests loans on loanable items (subject to certification).
- Equipment managers (`RoleCapability.EQUIPMENT_MANAGE` / `stock_managers()` + System Admins): add/edit
  equipment, retire it, print its labels, maintenance, decide loans (with SoD: never self-approve unless System Admin), ask the borrowers to bring
  the equipment back, cancel reservations.
- Club System Admins only: bring a retired item back. Nobody changes nor erases an item's history.
- Workshop certifiers (`RoleCapability.EQUIPMENT_CERTIFY` / Manufacturing & Workshop Lead + System Admins):
  grant/revoke machine certifications (with SoD: never self-certify unless System Admin).
"""

from django.db.models import Q

from apps.inventory.access import WORKSHOP_ROLE, stock_managers
from apps.members.authorization import access_context_for
from apps.members.models import Member, Membership, RoleCapability


def equipment_managers(prefix=""):
    """Active memberships (behind `prefix`) granting workshop equipment management."""
    active = Q(**{f"{prefix}end_date__isnull": True, f"{prefix}org_unit__is_active": True})
    by_cap = active & Q(**{f"{prefix}role__capabilities__contains": [RoleCapability.EQUIPMENT_MANAGE]})
    return by_cap | stock_managers(prefix)


def workshop_leads(prefix=""):
    active = Q(**{f"{prefix}end_date__isnull": True, f"{prefix}org_unit__is_active": True})
    return active & (
        Q(**{f"{prefix}role__capabilities__contains": [RoleCapability.EQUIPMENT_CERTIFY]})
        | Q(**{f"{prefix}role__code": WORKSHOP_ROLE})
    )


def managers():
    """The active equipment managers, for the notifications."""
    return list(Member.objects.filter(equipment_managers("memberships__"), is_active=True).distinct())


class EquipmentAccess:
    """Per-request answers to "may this viewer…?" about the workshop, backed by centralized `AccessContext`."""

    def __init__(self, request):
        self.ctx = access_context_for(request)
        self.viewer = self.ctx.user
        self.authenticated = self.ctx.is_authenticated
        self.is_admin = self.ctx.is_system_admin
        self._roles = None
        self._certified = None

    def _memberships(self):
        if self._roles is None:
            if not self.authenticated:
                self._roles = (False, False)
            else:
                can_mgr = (
                    self.ctx.has_explicit_capability(RoleCapability.EQUIPMENT_MANAGE)
                    or self.ctx.has_explicit_capability(RoleCapability.INVENTORY_MANAGE)
                    or self.ctx.has_explicit_capability(RoleCapability.PROCUREMENT_FULFILL)
                )
                can_cert = self.ctx.has_explicit_capability(RoleCapability.EQUIPMENT_CERTIFY)
                if not (can_mgr and can_cert):
                    mine = Membership.objects.filter(member=self.viewer)
                    can_mgr = can_mgr or mine.filter(equipment_managers()).exists()
                    can_cert = can_cert or mine.filter(workshop_leads()).exists()
                self._roles = (can_mgr, can_cert)
        return self._roles

    def is_viewer(self, member_id):
        return self.authenticated and member_id == self.viewer.pk

    def can_manage(self):
        return self.is_admin or self._memberships()[0]

    def can_restore(self):
        return self.is_admin

    def can_certify(self):
        return self.is_admin or self._memberships()[1]

    @property
    def certified_ids(self):
        """The equipment the viewer is certified on."""
        if self._certified is None:
            self._certified = set(
                self.viewer.equipment_certifications.filter(revoked_at__isnull=True).values_list(
                    "equipment_id", flat=True
                )
            ) if self.authenticated else set()
        return self._certified

    def is_certified(self, equipment):
        return equipment.id in self.certified_ids

    def may_use(self, equipment):
        """Certified when the equipment needs it."""
        return not equipment.requires_certification or self.is_certified(equipment)

    def can_cancel_reservation(self, reservation):
        return self.is_viewer(reservation.reserved_by_id) or self.can_manage()

    def sees_loan(self, loan):
        return self.can_manage() or self.is_viewer(loan.borrower_id)


def equipment_access_for(request):
    access = getattr(request, "_equipment_access", None)
    if access is None:
        access = EquipmentAccess(request)
        request._equipment_access = access
    return access
