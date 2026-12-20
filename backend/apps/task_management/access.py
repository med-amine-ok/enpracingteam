"""Who may do what in the work module (specification §14, guide §2.4, consolidated policy D-3).

- Every logged-in member sees the official work (Work Orders and Deliverables) of every department, read-only.
  A proposal is seen only by its author and the Heads who decide it.
- The "Head" of a department is whoever actively leads it (leadership role in the unit or an ancestor unit).
  Club admins act as Head across operational workflow units.
- The members assigned to a Deliverable update its progress and Milestones, report blockers and submit it.
- Confidential FCSS Scoring (Policy D-3):
  - Strictly isolated to Django superusers and the 3 dedicated non-leadership Ranking roles/groups:
      * `ranking-admin` / `Ranking Admins` — read access to scoring workspace, scores, dashboards, runs, audit
      * `ranking-config-admin` / `Ranking Config Admins` — formula versions & scoring configuration
      * `ranking-publish-admin` / `Ranking Publish Admins` — trigger calculation runs & publish results
  - NEVER granted via bare `is_staff`, `Admins` group, or Department Head leadership roles.
  - Department Heads (strictly for their own headed department(s)) may enter `QualityInput` marks
    (`/api/scoring/quality-inputs/`), receiving HTTP 404 for other departments and all other scoring routes.
  - Whoever lacks access receives HTTP 404 so confidential scoring endpoints do not appear to exist.
"""

from django.db.models import Q
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.members.access import is_club_admin
from apps.members.models import Membership, OrgUnit
from apps.members.services import RANKING_CODE_TO_GROUP, RANKING_GROUPS

from .models import Assignment

RANKING_ROLE_CODES: frozenset[str] = frozenset(RANKING_CODE_TO_GROUP.keys())


class Access:
    """Per-request answers, computed once and lazily."""

    def __init__(self, user):
        self.user = user
        self.authenticated = bool(getattr(user, "is_authenticated", False))
        self.is_admin = is_club_admin(user) if self.authenticated else False
        self._led = None
        self._assigned = None
        self._ranking_roles = None

    # --- Heads ---

    @property
    def led_unit_ids(self):
        """The units the viewer leads, and every unit below them."""
        if self._led is None:
            self._led = set()
            if self.authenticated:
                roots = Membership.objects.filter(
                    member=self.user, end_date__isnull=True, role__is_leadership=True
                ).values_list("org_unit_id", flat=True)
                for unit in OrgUnit.objects.filter(pk__in=list(roots)):
                    self._led.update(unit.descendant_ids())
        return self._led

    @property
    def is_head(self):
        return self.is_admin or bool(self.led_unit_ids)

    def heads(self, department_id):
        return self.is_admin or department_id in self.led_unit_ids

    def heads_any(self, *department_ids):
        return any(self.heads(pk) for pk in department_ids)

    def require_head(self, department_id, message=None):
        if not self.heads(department_id):
            raise PermissionDenied(message or "Only the Head of this department may do this.")

    # --- Assigned members ---

    @property
    def assigned_ids(self):
        """The Deliverables the viewer is actively assigned to."""
        if self._assigned is None:
            self._assigned = set()
            if self.authenticated:
                self._assigned = set(
                    Assignment.objects.filter(member=self.user, is_active=True).values_list("deliverable_id", flat=True)
                )
        return self._assigned

    def is_assigned(self, deliverable):
        return deliverable.pk in self.assigned_ids

    def works_on(self, deliverable):
        """Assigned to it, or Head of its department."""
        return self.is_assigned(deliverable) or self.heads(deliverable.work_order.department_id)

    def require_works_on(self, deliverable):
        if not self.works_on(deliverable):
            raise PermissionDenied("Only the members assigned to this Deliverable or its Head may do this.")

    # --- Proposals ---

    def sees_work_order(self, work_order):
        return work_order.is_official or work_order.proposed_by_id == self.user.pk or self.heads(work_order.department_id)

    def sees_deliverable(self, deliverable):
        return (
            deliverable.is_official and self.sees_work_order(deliverable.work_order)
            or deliverable.proposed_by_id == self.user.pk
            or self.heads(deliverable.work_order.department_id)
        )

    def visible_work_orders(self, queryset):
        if self.is_admin:
            return queryset
        return queryset.filter(
            Q(proposal_status__isnull=True) | Q(proposal_status="approved") | Q(proposed_by=self.user)
            | Q(department_id__in=self.led_unit_ids)
        )

    def visible_deliverables(self, queryset):
        if self.is_admin:
            return queryset
        official = (Q(proposal_status__isnull=True) | Q(proposal_status="approved")) & (
            Q(work_order__proposal_status__isnull=True) | Q(work_order__proposal_status="approved")
        )
        return queryset.filter(
            official | Q(proposed_by=self.user) | Q(work_order__department_id__in=self.led_unit_ids)
        )

    # --- Scoring (confidential, Policy D-3): 3 isolated non-leadership Ranking roles + superuser ---

    def _compute_ranking_roles(self) -> tuple[bool, bool, bool]:
        if self._ranking_roles is not None:
            return self._ranking_roles
        if not self.authenticated:
            self._ranking_roles = (False, False, False)
            return self._ranking_roles
        if self.user.is_superuser:
            self._ranking_roles = (True, True, True)
            return self._ranking_roles

        codes: set[str] = set()
        groups: set[str] = set(self.user.groups.filter(name__in=RANKING_GROUPS).values_list("name", flat=True))

        for role_code, group_name in Membership.objects.filter(
            member=self.user, end_date__isnull=True
        ).filter(
            Q(role__code__in=RANKING_ROLE_CODES) | Q(role__permission_group__name__in=RANKING_GROUPS)
        ).values_list("role__code", "role__permission_group__name"):
            if role_code:
                codes.add(role_code)
            if group_name:
                groups.add(group_name)

        from apps.projects.models import ProjectMember

        for role_code, group_name in ProjectMember.objects.filter(
            member=self.user, is_active=True, role_ref__isnull=False
        ).filter(
            Q(role_ref__code__in=RANKING_ROLE_CODES) | Q(role_ref__permission_group__name__in=RANKING_GROUPS)
        ).values_list("role_ref__code", "role_ref__permission_group__name"):
            if role_code:
                codes.add(role_code)
            if group_name:
                groups.add(group_name)

        is_rk_admin = "ranking-admin" in codes or "Ranking Admins" in groups
        is_rk_config = "ranking-config-admin" in codes or "Ranking Config Admins" in groups
        is_rk_publish = "ranking-publish-admin" in codes or "Ranking Publish Admins" in groups
        self._ranking_roles = (is_rk_admin, is_rk_config, is_rk_publish)
        return self._ranking_roles

    @property
    def is_scoring_admin(self):
        """True if superuser or holds active `ranking-admin` role / `Ranking Admins` group."""
        return self._compute_ranking_roles()[0]

    @property
    def is_scoring_config_admin(self):
        """True if superuser or holds active `ranking-config-admin` role / `Ranking Config Admins` group."""
        return self._compute_ranking_roles()[1]

    @property
    def is_scoring_publish_admin(self):
        """True if superuser or holds active `ranking-publish-admin` role / `Ranking Publish Admins` group."""
        return self._compute_ranking_roles()[2]

    @property
    def has_any_scoring_role(self):
        return any(self._compute_ranking_roles())

    @property
    def can_access_quality_inputs(self):
        """D-3: Ranking Admins (all departments) OR active Department Heads (own department(s) only)."""
        return self.is_scoring_admin or bool(self.led_unit_ids)

    def can_enter_quality(self, department_id):
        """D-3: Ranking Admins (any dept) or active Head strictly for their own headed department."""
        if self.is_scoring_admin:
            return True
        return bool(department_id and department_id in self.led_unit_ids)

    def sees_budget(self, department_id):
        """Budgets, weights and allocated points: the Heads who set them and the scoring admins (guide §12.2)."""
        return self.heads(department_id) or self.is_scoring_admin

    def capabilities(self):
        """What the screens may offer, from the backend (guide §2: never from role labels)."""
        result = {
            "is_head": self.is_head,
            "headed_department_ids": sorted(self.led_unit_ids) if not self.is_admin else None,
            "is_club_admin": self.is_admin,
        }
        # Absent, not false, for whoever has no scoring access: the key itself would reveal it (guide §2.1).
        if self.has_any_scoring_role:
            result["scoring"] = {
                "admin": self.is_scoring_admin,
                "config": self.is_scoring_config_admin,
                "publish": self.is_scoring_publish_admin,
            }
        return result


def access_for(request):
    cached = getattr(request, "_work_access", None)
    if cached is None:
        cached = Access(request.user)
        request._work_access = cached
    return cached


def hidden():
    """The answer of every scoring endpoint to whoever may not see it: as if it did not exist."""
    return NotFound()
