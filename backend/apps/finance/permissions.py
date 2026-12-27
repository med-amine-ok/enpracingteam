"""DRF permissions & object-level team isolation for the Procurement Budget Planner (/api/finance/plan/*).

SEC-C08 Hardening, with the rights decided on 26/12/2026 (apps/finance/access.py):
  - Everybody else is DENIED (`403`) on ALL `/api/finance/plan/*` routes.
  - Every block: the club admins (who edit them) and the members of Operations & Partnerships (read-only).
  - Scoped viewers/editors: the project managers and the Team Leads, strictly isolated to the `BudgetBlock`s
    of their projects or of their technical team (`fs_ic_ev` vs `mate_rov` isolation).
  - The plans of the seasons before the current one are read-only for everybody.
"""
from __future__ import annotations

from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.finance.access import FinanceAccess, finance_access_for
from apps.finance.models import BudgetBlock
from apps.finance.services.plan_seasons import is_past
from apps.members.authorization import AccessContext, access_context_for
from apps.projects.models import Project, ProjectStatus

OPEN_PROJECTS = (ProjectStatus.PLANNED, ProjectStatus.ACTIVE)


def _ctx(user_or_request) -> AccessContext:
    if hasattr(user_or_request, "user"):
        return access_context_for(user_or_request)
    return AccessContext(user_or_request)


def _is_global_plan_viewer(request) -> bool:
    return finance_access_for(request).can_see_all()


def _is_global_plan_editor(request) -> bool:
    return finance_access_for(request).can_manage()


def _scoped_team_unit_ids(ctx: AccessContext) -> set[int]:
    """Units whose budget plan blocks a project manager may access (those of their projects, and their
    technical team)."""
    units = set(FinanceAccess(ctx.user).unit_ids) if ctx.is_authenticated else set()
    if ctx.is_authenticated:
        managed_units = Project.objects.filter(
            Q(project_manager=ctx.user) | Q(parent_project__project_manager=ctx.user),
            status__in=OPEN_PROJECTS,
        ).values_list("org_unit_id", flat=True)
        for uid in managed_units:
            if uid is not None:
                units.add(uid)
                team_id = ctx.owning_technical_team_id(uid)
                if team_id is not None:
                    units.add(team_id)
    return units


def allowed_plan_block_ids(request) -> set[int] | None:
    """None = all blocks (global viewer); else the set of BudgetBlock PKs in the caller's scope."""
    if _is_global_plan_viewer(request):
        return None
    ctx = _ctx(request)
    if not ctx.is_authenticated:
        return set()
    units = _scoped_team_unit_ids(ctx)
    managed_project_ids = set(
        Project.objects.filter(
            Q(project_manager=ctx.user) | Q(parent_project__project_manager=ctx.user),
            status__in=OPEN_PROJECTS,
        ).values_list("pk", flat=True)
    )
    if not units and not managed_project_ids:
        return set()
    q = Q()
    if units:
        q |= Q(project__org_unit_id__in=units)
    if managed_project_ids:
        q |= Q(project_id__in=managed_project_ids) | Q(project__sub_projects__id__in=managed_project_ids)
    return set(BudgetBlock.objects.filter(q).distinct().values_list("pk", flat=True))


def plan_unit_ids(request) -> set[int] | None:
    """The units whose purchases the caller may put on the plan (None: all of them)."""
    return None if _is_global_plan_viewer(request) else _scoped_team_unit_ids(_ctx(request))


def can_view_plan_block(request, block: BudgetBlock) -> bool:
    allowed = allowed_plan_block_ids(request)
    return allowed is None or block.pk in allowed


def can_edit_plan_block(request, block: BudgetBlock) -> bool:
    if is_past(block.season):
        return False
    if _is_global_plan_editor(request):
        return True
    ctx = _ctx(request)
    if not ctx.is_authenticated:
        return False
    # The members of Operations who do not manage the block's project are read-only on the technical plan.
    units = _scoped_team_unit_ids(ctx)
    if block.project_id is None:
        return False
    project = block.project
    if project.org_unit_id is not None and project.org_unit_id in units:
        return True
    if project.project_manager_id == ctx.user.pk:
        return True
    if project.parent_project_id and project.parent_project.project_manager_id == ctx.user.pk:
        return True
    return False


def is_finance_plan_editor(user_or_request) -> bool:
    """Whether the caller can edit at least one procurement budget block."""
    if hasattr(user_or_request, "user"):
        if _is_global_plan_editor(user_or_request):
            return True
        ctx = access_context_for(user_or_request)
    else:
        ctx = AccessContext(user_or_request)
        if ctx.is_system_admin:
            return True
    if not ctx.is_authenticated:
        return False
    units = _scoped_team_unit_ids(ctx)
    if not units:
        return False
    return BudgetBlock.objects.filter(
        Q(project__org_unit_id__in=units)
        | Q(project__project_manager=ctx.user, project__status__in=OPEN_PROJECTS)
    ).exists()


def can_edit_plan(request, season) -> bool:
    """Whether the caller can edit at least one block of the season's plan."""
    blocks = BudgetBlock.objects.filter(season=season).select_related("season", "project__parent_project")
    return any(can_edit_plan_block(request, block) for block in blocks)


def can_start_plans(request) -> bool:
    """Who starts the plan of a season: the club admins."""
    return _is_global_plan_editor(request)


def can_access_finance_plan(request) -> bool:
    """SEC-C08: True for global finance viewers OR project managers with at least one accessible block."""
    if not request.user or not request.user.is_authenticated:
        return False
    if _is_global_plan_viewer(request):
        return True
    allowed = allowed_plan_block_ids(request)
    return bool(allowed)


class IsFinancePlanAccess(BasePermission):
    """Read-only endpoints on /api/finance/plan/* — denies Regular Members & unauthorized scopes."""

    message = _("You do not have permission to view the procurement budget plan.")

    def has_permission(self, request, view):
        return can_access_finance_plan(request)


class IsFinancePlanEditorOrReadOnly(BasePermission):
    message = _(
        "You do not have permission to access or modify this procurement budget plan."
    )

    def has_permission(self, request, view):
        if not can_access_finance_plan(request):
            return False
        if request.method in SAFE_METHODS:
            return True
        return is_finance_plan_editor(request)

    def has_object_permission(self, request, view, obj):
        block = obj if isinstance(obj, BudgetBlock) else getattr(obj, "block", None)
        if block is None:
            return _is_global_plan_editor(request) if request.method not in SAFE_METHODS else _is_global_plan_viewer(request)
        if request.method in SAFE_METHODS:
            return can_view_plan_block(request, block)
        return can_edit_plan_block(request, block)
