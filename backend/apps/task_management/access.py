"""Who may do what in the work module (specification §14, guide §2.4, Option B strict confidentiality).

- Delegates identity, scope, and team-board resolution to `apps.members.authorization.AccessContext`
  so `executive-bureau-member`, `dept-projet` boundaries, and `fs-team-board` subtrees are uniform.
- Confidential FCSS Scoring (Option B — Strict Club-Wide Confidentiality):
  - Strictly isolated to Django Superusers, the 3 dedicated Lane-2 Ranking Governance roles
    (`ranking-admin`, `ranking-config-admin`, `ranking-publish-admin`), Team Leads (Group 4A,
    scoped to their own `TECHNICAL_TEAM`), and Assigned Team Managers (Group 4B, scoped to their
    own `TECHNICAL_TEAM`).
  - Regular Members, Club/Technical Department Heads, Other Team Board Members (4C), Treasurer,
    Operations, and non-Superuser Club Admins without Ranking roles receive HTTP 404 on ALL
    `/api/scoring/*` endpoints (including `/api/scoring/quality-inputs/*`) and see zero scoring/ranking
    metadata (`scoring_cutoff_at`, `scoring` capability block).
  - One write-only exception: a Department Head may give a blind quality mark while validating a Deliverable of
    their own department (`marks_on_validation`). No response ever sends it back to them.
"""

from django.db.models import Q
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.members.authorization import AccessContext, access_context_for
from apps.projects.permissions import is_project_manager_of

from .models import Assignment


class Access:
    """Per-request answers, computed once via `AccessContext`."""

    def __init__(self, user, *, ctx: AccessContext | None = None):
        self.user = user
        self.ctx = ctx if ctx is not None else AccessContext(user)
        self.authenticated = self.ctx.is_authenticated
        self.is_admin = self.ctx.is_system_admin
        self._assigned = None

    # --- Heads & Team Boards ---

    @property
    def led_unit_ids(self):
        """All OrgUnit IDs this user leads/administers operationally (Club Dept + Poles stopping before
        TECHNICAL_TEAM, Technical Dept, and Full Technical Team Subtrees for Team Board), strictly
        excluding `executive-bureau-member` (SEC-C03, SEC-C10, SEC-C12)."""
        return self.ctx.operational_led_unit_ids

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

    def reviews(self, work_order):
        """Heads of its department, and the managers of its project. Whoever contributed to a Deliverable is
        excluded apart (`check_reviewer`), and reviewing opens no access to the quality marks."""
        return self.heads(work_order.department_id) or is_project_manager_of(self.user, work_order.project)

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

    # --- Scoring (Option B Strict Club-Wide Confidentiality) ---

    @property
    def is_scoring_admin(self):
        """Superuser or active `ranking-admin` / `Ranking Admins` group (NEVER via ProjectMember.role_ref!)."""
        return self.ctx.ranking_governance.is_admin

    @property
    def is_scoring_config_admin(self):
        """Superuser or active `ranking-config-admin` / `Ranking Config Admins` group."""
        return self.ctx.ranking_governance.is_config_admin

    @property
    def is_scoring_publish_admin(self):
        """Superuser or active `ranking-publish-admin` / `Ranking Publish Admins` group."""
        return self.ctx.ranking_governance.is_publish_admin

    @property
    def has_team_ranking_access(self):
        """Group 4A (Team Lead) or Group 4B (Assigned Team Manager) scoped strictly to own technical team."""
        return self.ctx.has_team_ranking_access

    @property
    def ranking_team_unit_ids(self):
        return self.ctx.ranking_team_unit_ids

    @property
    def has_any_scoring_role(self):
        return self.ctx.ranking_governance.any

    @property
    def can_access_scoring_workspace(self):
        """Superuser, Lane-2 Ranking Governance roles, or Team Lead/Team Manager (team-scoped)."""
        return self.ctx.can_access_ranking

    @property
    def can_access_quality_inputs(self):
        """Option B: ONLY Superusers, Ranking Admins (6E), Team Leads (4A), and Assigned Team Managers (4B).
        Department Heads (G2/G3), Regular Members (G5), Other Team Board (G4C), and non-SU Club Admins get 404!"""
        return self.ctx.can_access_quality_inputs

    def can_enter_quality(self, department_id):
        """Option B: Global for Superuser / Ranking Admins; own `TECHNICAL_TEAM` subtree for Team Lead / Team Manager."""
        return self.ctx.can_enter_quality_for_department(department_id)

    def marks_on_validation(self, department_id):
        """`can_enter_quality`, or the Head of that very department: a blind mark, given with the validation only."""
        return self.ctx.can_mark_quality_on_validation(department_id)

    def sees_budget(self, department_id):
        """Work Order budgets, weights and allocated points:
        - Operational Dept Heads (for their own dept) & Club Admins & Ranking Admins & Team Leads/Managers.
        - Option B Stealth: hidden from unauthorized Team Board members (Group 4C) so they never see
          scoring budget rubrics/weights."""
        if self.budgets_hidden:
            return False
        return self.heads(department_id) or self.is_scoring_admin

    @property
    def budgets_hidden(self):
        """Leads departments, but may not see budgets anywhere (Group 4C)."""
        return self.ctx.is_team_board_member and not self.ctx.can_access_ranking and not self.is_admin

    def capabilities(self):
        """What the screens may offer, from the backend (Option B: zero ranking/scoring keys when unauthorized)."""
        result = {
            "is_head": self.is_head,
            "headed_department_ids": sorted(self.led_unit_ids) if not self.is_admin else None,
            "is_club_admin": self.is_admin,
            "sets_budgets": self.is_head and not self.budgets_hidden,
        }
        # Absent, not false, for whoever has no scoring access (Option B stealth!).
        if self.has_any_scoring_role or self.has_team_ranking_access:
            result["scoring"] = {
                "admin": self.is_scoring_admin,
                "config": self.is_scoring_config_admin,
                "publish": self.is_scoring_publish_admin,
                "team_scoped": self.has_team_ranking_access and not self.has_any_scoring_role,
                "can_manage_quality_inputs": self.can_access_quality_inputs,
            }
        return result


def access_for(request):
    cached = getattr(request, "_tm_work_access", None)
    if cached is None:
        cached = Access(request.user, ctx=access_context_for(request))
        request._tm_work_access = cached
    return cached


def hidden():
    """The answer of every scoring endpoint to whoever may not see it: as if it did not exist (404)."""
    return NotFound()
