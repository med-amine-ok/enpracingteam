"""The operational API of the work module, under /api/work/ (Members and Heads). The scoring API is apart, in
scoring_views.py. Every change goes through a service (services/), which checks the workflow and logs it."""

from collections import Counter
from datetime import timedelta

from django.db import transaction
from django.db.models import Case, Prefetch, Q, Value, When
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.members.serializers import OrgUnitSummarySerializer
from apps.projects.models import Project

from . import serializers as s
from .access import access_for
from .models import (
    ActivityLog, Assignment, Blocker, BlockerInvolvement, BlockerStatus, Deliverable, DeliverableStatus,
    DepProposalAction, DependencyLink, DependencyProposal, DependencyState, LinkStatus, Milestone, NOT_OFFICIAL,
    ProjectDepartment, ProposalStatus, ReliefInterval, Season, Submission, WorkOrder, WorkOrderStatus,
)
from .services import blockers, deliverables, dependencies, progress, small_jobs, submissions, work_orders


def number(params, name):
    value = params.get(name)
    if value in (None, ""):
        return None
    if not str(value).isdigit():
        raise ValidationError({name: ["A number is expected."]})
    return int(value)


def date_param(params, name):
    value = params.get(name)
    if not value:
        return None
    try:
        return timezone.datetime.fromisoformat(value).date()
    except ValueError:
        raise ValidationError({name: ["A date (YYYY-MM-DD) is expected."]}) from None


def as_float(value):
    return None if value is None else float(value)


BUDGET_ACTIONS = ("weight_changed", "budget_changed")


def visible_activity(access, queryset):
    """Budget and weight changes stay with those who see the budget (guide §2.1): not even their name."""
    if access.is_admin or access.is_scoring_admin:
        return queryset
    return queryset.exclude(Q(action__in=BUDGET_ACTIONS) & ~Q(work_order__department_id__in=access.led_unit_ids))


def params(*names, ints=()):
    """The query filters of a list, for the API schema (strings, or numbers for `ints`)."""
    return [OpenApiParameter(name, int if name in ints else str) for name in (*names, *ints)]


WORK_ORDER_FILTERS = params("status", "proposals", "mine", "search", ints=("season", "department", "project", "subsystem"))
DELIVERABLE_FILTERS = params(
    "status", "dep_state", "execution_state", "assignee", "deadline_before", "deadline_after", "proposals", "search",
    ints=("work_order", "department", "season", "project", "subsystem"),
)
DEPENDENCY_FILTERS = params("state", "all", ints=("deliverable", "work_order", "department"))
BLOCKER_FILTERS = params("status", "mine", ints=("deliverable", "work_order", "department"))
ACTIVITY_FILTERS = params("entity_type", "action", ints=("deliverable", "work_order"))

ASSIGNMENTS = Prefetch("assignments", queryset=Assignment.objects.select_related("member"))
INVOLVEMENTS = Prefetch("involvements", queryset=BlockerInvolvement.objects.select_related("member"))
DELIVERABLE_LIST = ("work_order__department", "work_order__project", "subsystem", "lifecycle_step", "proposed_by")


def _wo_list_serializer(access):
    return s.WorkOrderSerializer if (access.is_head or access.is_scoring_admin) else s.WorkOrderMemberSerializer


def _wo_detail_serializer(access, work_order):
    return (
        s.WorkOrderDetailSerializer
        if access.sees_budget(work_order.department_id)
        else s.WorkOrderMemberDetailSerializer
    )


def _del_list_serializer(access):
    return s.DeliverableSerializer if (access.is_head or access.is_scoring_admin) else s.DeliverableMemberSerializer


def _del_detail_serializer(access, deliverable):
    return (
        s.DeliverableDetailSerializer
        if access.sees_budget(deliverable.work_order.department_id)
        else s.DeliverableMemberDetailSerializer
    )


def _season_serializer(access):
    # Option B Strict Confidentiality: only users with scoring/ranking access see `scoring_cutoff_at`.
    return s.SeasonSerializer if access.can_access_scoring_workspace else s.SeasonMemberSerializer


class Base(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]

    @property
    def access(self):
        return access_for(self.request)

    def done(self, instance, serializer_class=None, code=status.HTTP_200_OK):
        instance = self.get_queryset().get(pk=instance.pk)
        if serializer_class is None:
            serializer_class = self.detail_serializer_for(instance)
        return Response(serializer_class(instance, context=self.get_serializer_context()).data, status=code)

    def detail_serializer_for(self, instance):
        return self.detail_serializer


# --- Me, seasons, projects ---


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=s.WorkMeSerializer, summary="What the viewer may do in the work module, and the current season")
    def get(self, request):
        access = access_for(request)
        season = Season.objects.filter(is_active=True).first()
        season_cls = _season_serializer(access)
        return Response({
            **access.capabilities(),
            "current_season": season_cls(season, context={"request": request}).data if season else None,
        })


class SeasonViewSet(Base, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                    mixins.UpdateModelMixin):
    serializer_class = s.SeasonSerializer
    queryset = Season.objects.all()
    pagination_class = None

    def get_serializer_class(self):
        if getattr(self, "swagger_fake_view", False) or self.action in ("create", "update", "partial_update"):
            return s.SeasonSerializer
        return _season_serializer(self.access)

    def check_admin(self):
        if not self.access.is_admin:
            raise PermissionDenied("Only the club admins manage the seasons.")

    def _check_scoring_cutoff_write(self, serializer):
        # SEC-M07 / Option B: only Ranking Config Admins (or Superuser) may set or alter `scoring_cutoff_at`.
        if "scoring_cutoff_at" in serializer.validated_data:
            new_val = serializer.validated_data["scoring_cutoff_at"]
            old_val = getattr(serializer.instance, "scoring_cutoff_at", None) if serializer.instance is not None else None
            if new_val != old_val and not self.access.is_scoring_config_admin:
                raise PermissionDenied("Only a Ranking Configuration Administrator may modify scoring_cutoff_at.")

    def perform_create(self, serializer):
        self.check_admin()
        self._check_scoring_cutoff_write(serializer)
        serializer.save()

    def perform_update(self, serializer):
        self.check_admin()
        self._check_scoring_cutoff_write(serializer)
        serializer.save()

    @extend_schema(responses=s.SeasonOverviewSerializer, summary="A season's progress: the plain average of its executable projects, each with its departments")
    @action(detail=True)
    def overview(self, request, pk=None):
        season = self.get_object()
        total, _ = progress.season_progress(season)
        projects = []
        for project in progress.executable_season_projects(season).order_by("name"):
            value, by_department = progress.project_progress(project)
            projects.append({
                "id": project.pk, "name": project.name, "status": project.status, "progress": as_float(value),
                "departments": department_rows(by_department),
            })
        season_cls = _season_serializer(self.access)
        return Response({
            "season": season_cls(season, context={"request": request}).data,
            "progress": as_float(total), "projects": projects,
        })


def department_rows(by_department):
    from apps.members.models import OrgUnit

    units = {unit.pk: unit for unit in OrgUnit.objects.filter(pk__in=list(by_department))}
    return [
        {**OrgUnitSummarySerializer(units[pk]).data, "progress": as_float(value)}
        for pk, value in sorted(by_department.items(), key=lambda item: units[item[0]].name)
    ]


class ProjectProgressViewSet(Base):
    """The projects seen through the work hierarchy (Season → Project → Department)."""

    pagination_class = None
    queryset = Project.objects.select_related("season", "parent_project").order_by("name")

    @extend_schema(
        parameters=params(ints=("season",)),
        responses=s.WorkProjectProgressSerializer(many=True),
        operation_id="work_projects_list",
        summary="The projects, their season, participating departments and progress",
    )
    def list(self, request):
        season = number(request.query_params, "season")
        rows = []
        projects = self.get_queryset()
        if season:
            projects = projects.filter(season_id=season)
        for project in projects:
            value, by_department = progress.project_progress(project)
            rows.append({
                "id": project.pk, "name": project.name, "status": project.status, "season": project.season_id,
                "progress": as_float(value), "departments": department_rows(by_department),
            })
        return Response(rows)

    @extend_schema(
        responses=s.ProjectOverviewSerializer,
        operation_id="work_projects_retrieve",
        summary="A project's departments, their Work Orders and progress",
    )
    def retrieve(self, request, pk=None):
        project = get_object_or_404(self.get_queryset(), pk=pk)
        value, by_department = progress.project_progress(project)
        wo_filter = (
            Q(project=project) | Q(project__parent_project=project)
            if project.is_program
            else Q(project=project)
        )
        work_orders_ = self.access.visible_work_orders(
            WorkOrder.objects.filter(wo_filter).select_related(
                "department", "project", "subsystem", "coordinator", "proposed_by", "small_job"
            ).prefetch_related("deliverables")
        )
        wo_cls = _wo_list_serializer(self.access)
        is_pm = project.project_manager_id == request.user.pk or (
            project.parent_project_id is not None
            and project.parent_project.project_manager_id == request.user.pk
        )
        return Response({
            "id": project.pk, "name": project.name, "status": project.status, "season": project.season_id,
            "progress": as_float(value), "departments": department_rows(by_department),
            "work_orders": wo_cls(work_orders_, many=True, context=self.get_serializer_context()).data,
            "can_manage": self.access.is_admin or is_pm,
        })

    @extend_schema(
        request=s.ProjectSetupSerializer,
        responses=s.ProjectOverviewSerializer,
        summary="Set the project's season and participating departments (club admins, its manager)",
    )
    @action(detail=True, methods=["post"])
    def setup(self, request, pk=None):
        project = get_object_or_404(self.get_queryset(), pk=pk)
        is_pm = project.project_manager_id == request.user.pk or (
            project.parent_project_id is not None
            and project.parent_project.project_manager_id == request.user.pk
        )
        if not (self.access.is_admin or is_pm):
            raise PermissionDenied("Only the club admins and the project manager set this.")
        serializer = s.ProjectSetupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data
        if "season" in validated:
            season = validated["season"]
            project.season = get_object_or_404(Season, pk=season) if season else None
            project.save(update_fields=["season", "updated_at"])
        if "departments" in validated:
            wanted = {int(uid) for uid in validated["departments"]}
            ProjectDepartment.objects.filter(project=project).exclude(org_unit_id__in=wanted).delete()
            for unit in wanted:
                ProjectDepartment.objects.get_or_create(project=project, org_unit_id=unit)
        return self.retrieve(request, pk)


# --- Work Orders ---


class WorkOrderViewSet(Base, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    serializer_class = s.WorkOrderSerializer
    detail_serializer = s.WorkOrderDetailSerializer

    def detail_serializer_for(self, instance):
        return _wo_detail_serializer(self.access, instance)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return WorkOrder.objects.none()
        if self.action == "list":
            queryset = WorkOrder.objects.select_related(
                "department", "project", "subsystem", "coordinator", "proposed_by", "season", "small_job",
            ).prefetch_related("deliverables")
        else:
            queryset = WorkOrder.objects.select_related(
                "department", "project", "subsystem", "coordinator", "proposed_by", "proposal_decided_by",
                "created_by", "season", "budget_rubric", "small_job__person",
            ).prefetch_related(Prefetch("deliverables", queryset=Deliverable.objects.prefetch_related(ASSIGNMENTS)))
        return self.access.visible_work_orders(queryset)

    def get_serializer_class(self):
        return self.detail_serializer if self.action == "retrieve" else s.WorkOrderSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        cls = self.detail_serializer_for(instance)
        return Response(cls(instance, context=self.get_serializer_context()).data)

    @extend_schema(parameters=WORK_ORDER_FILTERS, summary="Work Orders (official ones for everybody; proposals for their author and Heads)")
    def list(self, request, *args, **kwargs):
        params_ = request.query_params
        queryset = self.get_queryset()
        for name in ("season", "department", "project", "subsystem"):
            value = number(params_, name)
            if value:
                queryset = queryset.filter(**{f"{name}_id": value})
        if params_.get("status"):
            queryset = queryset.filter(status__in=params_["status"].split(","))
        proposals = params_.get("proposals")
        if proposals == "only":
            queryset = queryset.filter(proposal_status__in=NOT_OFFICIAL)
        elif proposals != "include":
            queryset = queryset.exclude(proposal_status__in=NOT_OFFICIAL)
        if params_.get("mine"):
            queryset = queryset.filter(
                Q(deliverables__assignments__member=request.user, deliverables__assignments__is_active=True)
                | Q(coordinator=request.user) | Q(proposed_by=request.user)
            ).distinct()
        if params_.get("search"):
            words = params_["search"].strip()
            queryset = queryset.filter(Q(title__icontains=words) | Q(code__icontains=words))
        page = self.paginate_queryset(queryset)
        cls = _wo_list_serializer(self.access)
        return self.get_paginated_response(cls(page, many=True, context=self.get_serializer_context()).data)

    @extend_schema(
        parameters=[OpenApiParameter("proposal", str, description="Set to '1' to force creating a proposal.")],
        request=s.WorkOrderWriteSerializer,
        responses=s.WorkOrderDetailSerializer,
        summary="A Head creates an official Work Order; anybody else's is a proposal (submit=false: a draft)",
    )
    def create(self, request):
        serializer = s.WorkOrderWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("reason", None)
        submit = data.pop("submit", True)
        as_proposal = request.query_params.get("proposal") == "1" or not self.access.heads(data["department"].pk)
        if as_proposal:
            work_order = work_orders.propose(request.user, data, submit=submit)
        else:
            work_order = work_orders.create(request.user, data)
        return self.done(work_order, code=status.HTTP_201_CREATED)

    @extend_schema(
        request=s.SmallJobWriteSerializer,
        responses={201: s.WorkOrderDetailSerializer},
        summary="A small job (a Work Order with one Deliverable): a Head's starts at once, anybody else's is a proposal",
    )
    @action(detail=False, methods=["post"], url_path="small-job")
    def small_job(self, request):
        serializer = s.SmallJobWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        work_order = small_jobs.submit(self.access, dict(serializer.validated_data))
        return self.done(work_order, code=status.HTTP_201_CREATED)

    @extend_schema(request=s.WorkOrderUpdateSerializer, responses=s.WorkOrderDetailSerializer,
                   summary="Edit (Heads; the author while the proposal is pending)")
    def partial_update(self, request, pk=None):
        work_order = self.get_object()
        rights = s.work_order_rights(self.access, work_order)
        if not rights["edit"]:
            raise PermissionDenied("You may not edit this Work Order.")
        serializer = s.WorkOrderUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        reason = data.pop("reason", "")
        terms = data.pop("small_job", None)
        if "budget_tier" in data and not self.access.heads(work_order.department_id):
            raise PermissionDenied("Only the Head sets the budget.")
        if terms is not None or small_jobs.pending(work_order) is not None:
            work_order = small_jobs.update(request.user, work_order, data, terms or {}, reason=reason)
        else:
            work_order = work_orders.update(request.user, work_order, data, reason=reason)
        return self.done(work_order)

    def head_only(self, work_order):
        self.access.require_head(work_order.department_id)

    @extend_schema(request=None, responses=s.WorkOrderDetailSerializer, summary="Submit a draft proposal, or a rejected one once corrected")
    @action(detail=True, methods=["post"], url_path="submit-proposal")
    def submit_proposal(self, request, pk=None):
        work_order = self.get_object()
        service = work_orders if small_jobs.pending(work_order) is None else small_jobs
        return self.done(service.submit_proposal(request.user, work_order))

    @extend_schema(request=s.WorkOrderApproveSerializer(partial=True), responses=s.WorkOrderDetailSerializer,
                   summary="Approve the proposal; a small job starts at once, with what the Head decides")
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        work_order = self.get_object()
        self.head_only(work_order)
        if small_jobs.pending(work_order) is None:
            return self.done(work_orders.approve(request.user, work_order, request.data.get("note", "")))
        serializer = s.WorkOrderApproveSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        terms = dict(serializer.validated_data)
        note = terms.pop("note", "")
        budget_tier = terms.pop("budget_tier", None)
        if not self.access.sees_budget(work_order.department_id):
            budget_tier = None
        return self.done(small_jobs.approve(request.user, work_order, terms, budget_tier=budget_tier, note=note))

    @extend_schema(request=s.WorkNoteSerializer, responses=s.WorkOrderDetailSerializer, summary="Reject the proposal")
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        work_order = self.get_object()
        self.head_only(work_order)
        return self.done(work_orders.reject(request.user, work_order, request.data.get("note", "")))

    @extend_schema(request=None, responses=s.WorkOrderDetailSerializer, summary="Draft → planning")
    @action(detail=True, methods=["post"], url_path="to-planning")
    def to_planning(self, request, pk=None):
        work_order = self.get_object()
        self.head_only(work_order)
        return self.done(work_orders.to_planning(request.user, work_order))

    @extend_schema(request=None, responses=s.WorkOrderDetailSerializer,
                   summary="Activate: the credit plan must be valid (budget, dates, weights = 100 %)")
    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        work_order = self.get_object()
        self.head_only(work_order)
        return self.done(work_orders.activate(request.user, work_order))

    @extend_schema(
        request=s.WorkReasonSerializer,
        responses=s.WorkOrderDetailSerializer,
        summary="Explicitly complete an active/in-progress Work Order once all active Deliverables are validated",
    )
    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        work_order = self.get_object()
        self.head_only(work_order)
        return self.done(work_orders.complete(request.user, work_order, request.data.get("reason", "")))

    @extend_schema(request=s.WorkReasonSerializer, responses=s.WorkOrderDetailSerializer, summary="Cancel (reason required)")
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        work_order = self.get_object()
        self.head_only(work_order)
        return self.done(work_orders.cancel(request.user, work_order, request.data.get("reason", "")))

    @extend_schema(
        responses=s.WorkOrderStatusHistorySerializer(many=True),
        summary="Status transition history of this Work Order",
    )
    @action(detail=True, pagination_class=None)
    def history(self, request, pk=None):
        work_order = self.get_object()
        rows = work_order.status_history.select_related("changed_by")
        return Response(s.WorkOrderStatusHistorySerializer(rows, many=True).data)

    @extend_schema(request=s.RubricSerializer, responses=s.WorkOrderDetailSerializer,
                   summary="The four budget ratings; the suggested budget comes back in `rubric`")
    @action(detail=True, methods=["post"])
    def rubric(self, request, pk=None):
        work_order = self.get_object()
        self.head_only(work_order)
        serializer = s.RubricSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        work_orders.set_rubric(request.user, work_order, serializer.validated_data)
        return self.done(work_order)

    @extend_schema(request=s.WeightsSerializer, responses=s.WorkOrderDetailSerializer,
                   summary="Set the Deliverables' official weights (hard-locked once active; superuser override with reason)")
    @action(detail=True, methods=["post"])
    def weights(self, request, pk=None):
        work_order = self.get_object()
        self.head_only(work_order)
        serializer = s.WeightsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deliverables.set_weights(request.user, work_order, serializer.validated_data["weights"],
                                 reason=serializer.validated_data.get("reason", ""))
        return self.done(work_order)

    @extend_schema(responses=s.ActivitySerializer(many=True), summary="The Work Order's activity, its Deliverables' included")
    @action(detail=True)
    def activity(self, request, pk=None):
        work_order = self.get_object()
        rows = visible_activity(
            self.access,
            ActivityLog.objects.filter(work_order=work_order).select_related("actor", "work_order", "deliverable__work_order"),
        )
        # SEC-H12: Hide unapproved Deliverable proposal activity inside WorkOrder activity feed.
        if not self.access.is_admin:
            rows = rows.filter(
                Q(deliverable__isnull=True)
                | Q(deliverable__proposal_status__isnull=True)
                | Q(deliverable__proposal_status=ProposalStatus.APPROVED)
                | Q(deliverable__proposed_by=self.request.user)
                | Q(deliverable__work_order__department_id__in=self.access.led_unit_ids)
            )
        page = self.paginate_queryset(rows)
        return self.get_paginated_response(s.ActivitySerializer(page, many=True, context=self.get_serializer_context()).data)

    @extend_schema(responses=s.DependencyLinkSerializer(many=True),
                   summary="The dependencies of its Deliverables (derived: no Work Order dependency table, §10.9)")
    @action(detail=True, pagination_class=None)
    def dependencies(self, request, pk=None):
        work_order = self.get_object()
        links = links_queryset().filter(Q(prerequisite__work_order=work_order) | Q(dependent__work_order=work_order))
        return Response(s.DependencyLinkSerializer(links, many=True, context=self.get_serializer_context()).data)


# --- Deliverables ---


class DeliverableViewSet(Base, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    serializer_class = s.DeliverableSerializer
    detail_serializer = s.DeliverableDetailSerializer

    def detail_serializer_for(self, instance):
        return _del_detail_serializer(self.access, instance)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Deliverable.objects.none()
        queryset = Deliverable.objects.select_related(*DELIVERABLE_LIST, "work_order__season").prefetch_related(ASSIGNMENTS)
        if self.action != "list":
            queryset = queryset.select_related("proposal_decided_by", "first_complete").prefetch_related(
                Prefetch("milestones", queryset=Milestone.objects.select_related("created_by", "completed_by")
                         .prefetch_related("dependency_links")),
                Prefetch("submissions", queryset=Submission.objects.select_related(
                    "submitted_by", "review__reviewer", "review__revision").prefetch_related("evidence")),
                Prefetch("prerequisite_links", queryset=links_queryset()),
                Prefetch("dependents_links", queryset=links_queryset()),
                Prefetch("blockers", queryset=blockers_queryset()),
                Prefetch("relief_intervals", queryset=ReliefInterval.objects.select_related("claimed_by", "decided_by")),
            )
        return self.access.visible_deliverables(queryset)

    def get_serializer_class(self):
        return self.detail_serializer if self.action == "retrieve" else s.DeliverableSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        cls = self.detail_serializer_for(instance)
        return Response(cls(instance, context=self.get_serializer_context()).data)

    @extend_schema(parameters=DELIVERABLE_FILTERS, summary="Deliverables across Work Orders, with filters (My Work: assignee=me)")
    def list(self, request, *args, **kwargs):
        params_ = request.query_params
        queryset = self.get_queryset()
        for name, field in (
            ("work_order", "work_order_id"),
            ("department", "work_order__department_id"),
            ("season", "work_order__season_id"),
            ("project", "work_order__project_id"),
            ("subsystem", "subsystem_id"),
        ):
            value = number(params_, name)
            if value:
                queryset = queryset.filter(**{field: value})
        for name, field in (("status", "status__in"), ("dep_state", "dep_state__in"),
                            ("execution_state", "execution_state__in")):
            if params_.get(name):
                queryset = queryset.filter(**{field: params_[name].split(",")})
        assignee = params_.get("assignee")
        if assignee:
            member = request.user.pk if assignee == "me" else number(params_, "assignee")
            queryset = queryset.filter(assignments__member_id=member, assignments__is_active=True).distinct()
        before, after = date_param(params_, "deadline_before"), date_param(params_, "deadline_after")
        if before:
            queryset = queryset.filter(original_deadline__lte=before)
        if after:
            queryset = queryset.filter(original_deadline__gte=after)
        proposals = params_.get("proposals")
        if proposals == "only":
            queryset = queryset.filter(proposal_status__in=NOT_OFFICIAL)
        elif proposals != "include":
            queryset = queryset.exclude(proposal_status__in=NOT_OFFICIAL)
        if params_.get("search"):
            words = params_["search"].strip()
            queryset = queryset.filter(Q(title__icontains=words) | Q(code__icontains=words))
        queryset = queryset.order_by("original_deadline", "pk")
        page = self.paginate_queryset(queryset)
        cls = _del_list_serializer(self.access)
        return self.get_paginated_response(cls(page, many=True, context=self.get_serializer_context()).data)

    def work_order_for_create(self, request):
        work_order = get_object_or_404(
            self.access.visible_work_orders(WorkOrder.objects.select_related("department")),
            pk=number(request.data, "work_order") or 0,
        )
        return work_order

    @extend_schema(
        parameters=[OpenApiParameter("proposal", str, description="Set to '1' to force creating a proposal.")],
        request=s.DeliverableWriteSerializer,
        responses=s.DeliverableDetailSerializer,
        summary="A Head creates an official Deliverable; anybody else's is a proposal. Body: work_order + fields",
    )
    def create(self, request):
        work_order = self.work_order_for_create(request)
        serializer = s.DeliverableWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("work_order", None)
        members = data.pop("member_ids", [])
        justification = data.pop("justification", "")
        submit = data.pop("submit", True)
        weight = data.pop("weight", None)
        for name in ("reason", "note"):
            data.pop(name, None)
        if self.access.heads(work_order.department_id) and request.query_params.get("proposal") != "1":
            with transaction.atomic():  # a refused weight leaves no Deliverable behind
                deliverable = deliverables.create(request.user, work_order, data, members)
                if weight is not None:
                    deliverables.set_weights(request.user, work_order, {deliverable.pk: weight},
                                             reason=request.data.get("reason", ""), partial=True)
        else:
            deliverable = deliverables.propose(request.user, work_order, data, justification=justification, submit=submit)
        return self.done(deliverable, code=status.HTTP_201_CREATED)

    @extend_schema(request=s.DeliverableWriteSerializer, responses=s.DeliverableDetailSerializer,
                   summary="Edit the official details (Head; dates hard-locked once active except superuser override)")
    def partial_update(self, request, pk=None):
        deliverable = self.get_object()
        rights = s.deliverable_rights(self.access, deliverable)
        if not rights["edit"]:
            raise PermissionDenied("You may not edit this Deliverable.")
        serializer = s.DeliverableWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = {key: value for key, value in serializer.validated_data.items() if key in deliverables.OFFICIAL_FIELDS}
        weight, reason = serializer.validated_data.get("weight"), serializer.validated_data.get("reason", "")
        with transaction.atomic():  # the weight and the details, or neither
            if weight is not None:
                self.access.require_head(deliverable.work_order.department_id)
                deliverables.set_weights(request.user, deliverable.work_order, {deliverable.pk: weight},
                                         reason=reason, partial=True)
            deliverables.update(request.user, deliverable, data, reason=reason)
        return self.done(deliverable)

    def head_only(self, deliverable):
        self.access.require_head(deliverable.work_order.department_id)

    @extend_schema(request=None, responses=s.DeliverableDetailSerializer)
    @action(detail=True, methods=["post"], url_path="submit-proposal")
    def submit_proposal(self, request, pk=None):
        return self.done(deliverables.submit_proposal(request.user, self.get_object()))

    @extend_schema(request=s.DeliverableWriteSerializer(partial=True), responses=s.DeliverableDetailSerializer,
                   summary="Approve the proposal, setting its official criteria, dates, weight and members")
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        deliverable = self.get_object()
        self.head_only(deliverable)
        serializer = s.DeliverableWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("work_order", None)
        members = data.pop("member_ids", [])
        note = data.pop("note", "")
        for name in ("justification", "submit", "reason"):
            data.pop(name, None)
        return self.done(deliverables.approve(request.user, deliverable, data, members, note))

    @extend_schema(request=s.WorkNoteSerializer, responses=s.DeliverableDetailSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        deliverable = self.get_object()
        self.head_only(deliverable)
        return self.done(deliverables.reject(request.user, deliverable, request.data.get("note", "")))

    @extend_schema(request=None, responses=s.DeliverableDetailSerializer, summary="Draft → ready (Head)")
    @action(detail=True, methods=["post"], url_path="mark-ready")
    def mark_ready(self, request, pk=None):
        deliverable = self.get_object()
        self.head_only(deliverable)
        return self.done(deliverables.mark_ready(request.user, deliverable))

    @extend_schema(request=None, responses=s.DeliverableDetailSerializer,
                   summary="Start, or resume after a revision request (assigned members, Head)")
    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        deliverable = self.get_object()
        self.access.require_works_on(deliverable)
        return self.done(deliverables.start(request.user, deliverable))

    @extend_schema(request=None, responses=s.DeliverableDetailSerializer,
                   summary="Explicitly resume work after a revision request (REVISION_REQUESTED → IN_PROGRESS)")
    @action(detail=True, methods=["post"])
    def resume(self, request, pk=None):
        deliverable = self.get_object()
        self.access.require_works_on(deliverable)
        return self.done(deliverables.resume(request.user, deliverable))

    @extend_schema(request=s.WorkReasonSerializer, responses=s.DeliverableDetailSerializer,
                   summary="Cancel; its weight goes equally to the other active Deliverables")
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        deliverable = self.get_object()
        self.head_only(deliverable)
        return self.done(deliverables.cancel(request.user, deliverable, request.data.get("reason", "")))

    @extend_schema(request=s.WorkReasonSerializer, responses=s.DeliverableDetailSerializer,
                   summary="Reopen a validated Deliverable (explicit, audited)")
    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        deliverable = self.get_object()
        self.head_only(deliverable)
        return self.done(deliverables.reopen(request.user, deliverable, request.data.get("reason", "")))

    @extend_schema(request=s.WorkProgressSerializer, responses=s.DeliverableDetailSerializer,
                   summary="The progress slider, 0–100 % (assigned members, Head)")
    @action(detail=True, methods=["post"])
    def progress(self, request, pk=None):
        deliverable = self.get_object()
        self.access.require_works_on(deliverable)
        serializer = s.WorkProgressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deliverables.update_progress(request.user, deliverable, serializer.validated_data["progress"],
                                     serializer.validated_data["note"])
        return self.done(deliverable)

    @extend_schema(request=s.AssignSerializer, responses=s.DeliverableDetailSerializer,
                   summary="Assign a member (Head; frozen once FCSS exists)")
    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        deliverable = self.get_object()
        self.head_only(deliverable)
        serializer = s.AssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        deliverables.assign(request.user, deliverable, data["member"], data["role"], data["reason"])
        return self.done(deliverable)

    @extend_schema(
        responses=s.AssignmentHistorySerializer(many=True),
        summary="Assignment history of this Deliverable",
    )
    @action(detail=True, url_path="assignments/history", pagination_class=None)
    def assignment_history(self, request, pk=None):
        deliverable = self.get_object()
        rows = deliverable.assignment_history.select_related("member", "changed_by")
        return Response(s.AssignmentHistorySerializer(rows, many=True).data)

    @extend_schema(request=s.MilestoneWriteSerializer, responses=s.MilestoneSerializer,
                   summary="Add a Milestone (assigned members, Head)")
    @action(detail=True, methods=["post"])
    def milestones(self, request, pk=None):
        deliverable = self.get_object()
        self.access.require_works_on(deliverable)
        serializer = s.MilestoneWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        milestone = deliverables.create_milestone(request.user, deliverable, **serializer.validated_data)
        return Response(s.MilestoneSerializer(milestone, context=self.get_serializer_context()).data,
                        status=status.HTTP_201_CREATED)

    @extend_schema(
        request=s.WorkSubmitSerializer,
        responses={200: s.DeliverableDetailSerializer, 201: s.DeliverableDetailSerializer},
        summary="Submit the work with its evidence (assigned members; idempotent 200 on duplicate pending submit)",
    )
    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        deliverable = self.get_object()
        serializer = s.WorkSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        _submission, created = submissions.submit(
            request.user, deliverable, data["submission_note"], data["evidence"], data["declares_complete"]
        )
        return self.done(deliverable, code=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @extend_schema(request=s.ReliefIntervalSerializer, responses=s.DeliverableDetailSerializer,
                   summary="Claim deadline relief for a period the work was genuinely prevented")
    @action(detail=True, methods=["post"])
    def relief(self, request, pk=None):
        deliverable = self.get_object()
        self.access.require_works_on(deliverable)
        serializer = s.ReliefIntervalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dependencies.claim(request.user, deliverable, dict(serializer.validated_data))
        return self.done(deliverable, code=status.HTTP_201_CREATED)

    @extend_schema(methods=["GET"], responses=s.DeliverableCommentSerializer(many=True),
                   summary="The comments, the oldest first")
    @extend_schema(methods=["POST"], request=s.DeliverableCommentSerializer,
                   responses={201: s.DeliverableCommentSerializer}, summary="Comment on a Deliverable (any member)")
    @action(detail=True, methods=["get", "post"], pagination_class=None)
    def comments(self, request, pk=None):
        deliverable = self.get_object()
        context = self.get_serializer_context()
        if request.method == "GET":
            rows = deliverable.comments.select_related("author")
            return Response(s.DeliverableCommentSerializer(rows, many=True, context=context).data)
        serializer = s.DeliverableCommentSerializer(data=request.data, context=context)
        serializer.is_valid(raise_exception=True)
        row = deliverables.comment(request.user, deliverable, serializer.validated_data["content"])
        return Response(s.DeliverableCommentSerializer(row, context=context).data, status=status.HTTP_201_CREATED)

    @extend_schema(parameters=[OpenApiParameter("comment_id", int, OpenApiParameter.PATH)], request=None,
                   responses={204: None}, summary="Delete a comment (its author or a club admin)")
    @action(detail=True, methods=["delete"], url_path=r"comments/(?P<comment_id>\d+)")
    def delete_comment(self, request, pk=None, comment_id=None):
        comment = get_object_or_404(self.get_object().comments, pk=comment_id)
        if not (self.access.is_admin or comment.author_id == request.user.pk):
            raise PermissionDenied("Only its author deletes a comment.")
        comment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses=s.ActivitySerializer(many=True), summary="The Deliverable's activity")
    @action(detail=True)
    def activity(self, request, pk=None):
        deliverable = self.get_object()
        rows = visible_activity(self.access, ActivityLog.objects.filter(deliverable=deliverable).select_related(
            "actor", "work_order"))
        page = self.paginate_queryset(rows)
        return self.get_paginated_response(s.ActivitySerializer(page, many=True, context=self.get_serializer_context()).data)

    @extend_schema(responses=s.ProgressLogEntrySerializer(many=True), summary="The progress updates of a Deliverable")
    @action(detail=True, url_path="progress-log", pagination_class=None)
    def progress_log(self, request, pk=None):
        deliverable = self.get_object()
        rows = deliverable.progress_log.select_related("recorded_by")[:100]
        return Response([
            {"id": row.pk, "progress": row.progress_pct, "note": row.note, "recorded_at": row.recorded_at,
             "recorded_by": str(row.recorded_by) if row.recorded_by else None}
            for row in rows
        ])


class MilestoneViewSet(Base, mixins.RetrieveModelMixin):
    serializer_class = s.MilestoneSerializer
    detail_serializer = s.MilestoneSerializer

    def get_queryset(self):
        return Milestone.objects.select_related("deliverable__work_order", "created_by", "completed_by").prefetch_related(
            "dependency_links"
        )

    def get_object(self):
        milestone = super().get_object()
        if not self.access.sees_deliverable(milestone.deliverable):
            raise PermissionDenied()
        return milestone

    @extend_schema(request=s.MilestoneWriteSerializer, responses=s.MilestoneSerializer)
    def partial_update(self, request, pk=None):
        milestone = self.get_object()
        self.access.require_works_on(milestone.deliverable)
        serializer = s.MilestoneWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return self.done(deliverables.update_milestone(request.user, milestone, serializer.validated_data))

    def destroy(self, request, pk=None):
        milestone = self.get_object()
        self.access.require_head(milestone.deliverable.work_order.department_id)
        deliverables.delete_milestone(request.user, milestone)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=s.MilestoneCompleteSerializer, responses=s.MilestoneSerializer,
                   summary="Completed or not completed (assigned members, Head)")
    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        milestone = self.get_object()
        self.access.require_works_on(milestone.deliverable)
        serializer = s.MilestoneCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return self.done(deliverables.set_completed(request.user, milestone, data["is_completed"], data["note"]))

    @extend_schema(request=s.WorkReasonSerializer, responses=s.MilestoneSerializer,
                   summary="Cancel (Head); refused when a dependency refers to it")
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        milestone = self.get_object()
        self.access.require_head(milestone.deliverable.work_order.department_id)
        return self.done(deliverables.cancel_milestone(request.user, milestone, request.data.get("reason", "")))

    @extend_schema(responses=s.MilestoneHistorySerializer(many=True))
    @action(detail=True, pagination_class=None)
    def history(self, request, pk=None):
        milestone = self.get_object()
        return Response(s.MilestoneHistorySerializer(milestone.history.select_related("changed_by"), many=True).data)


class AssignmentViewSet(Base):
    queryset = Assignment.objects.select_related("deliverable__work_order", "member")

    @extend_schema(request=s.WorkReasonSerializer, responses=None, summary="Unassign (Head, audited; frozen once FCSS exists)")
    @action(detail=True, methods=["post"])
    def unassign(self, request, pk=None):
        assignment = self.get_object()
        self.access.require_head(assignment.deliverable.work_order.department_id)
        deliverables.unassign(request.user, assignment, request.data.get("reason", ""))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=s.RoleSerializer, responses=None, summary="Lead or member (Head)")
    @action(detail=True, methods=["post"])
    def role(self, request, pk=None):
        assignment = self.get_object()
        self.access.require_head(assignment.deliverable.work_order.department_id)
        role = request.data.get("role")
        if role not in ("lead", "member"):
            raise ValidationError({"role": ["lead or member"]})
        deliverables.set_role(request.user, assignment, role)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SubmissionViewSet(Base):
    queryset = Submission.objects.select_related("deliverable__work_order")

    @extend_schema(request=s.ReviewWriteSerializer, responses=None,
                   summary="The single review of a submission: validated, or revision requested")
    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        submission = self.get_object()
        serializer = s.ReviewWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submissions.review(self.access, submission, serializer.validated_data)
        return Response(status=status.HTTP_201_CREATED)


# --- Dependencies ---


def links_queryset():
    return DependencyLink.objects.select_related(
        "prerequisite__work_order", "dependent__work_order", "release_milestone", "created_by", "approved_by",
        "manual_release_by",
    )


def blockers_queryset():
    return Blocker.objects.select_related(
        "deliverable__work_order", "work_order", "reported_by", "resolved_by", "resolver", "responsible_unit",
        "validation__validated_by", "resolution__resolved_by",
    ).prefetch_related(INVOLVEMENTS)


class DependencyViewSet(Base, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    serializer_class = s.DependencyLinkSerializer
    detail_serializer = s.DependencyLinkSerializer

    def get_queryset(self):
        return links_queryset()

    @extend_schema(parameters=DEPENDENCY_FILTERS, summary="Dependencies (filters: deliverable, work_order, department, state=waiting|released, all=1)")
    def list(self, request, *args, **kwargs):
        params_ = request.query_params
        queryset = self.get_queryset()
        if not params_.get("all"):
            queryset = queryset.filter(link_status=LinkStatus.ACTIVE)
        deliverable = number(params_, "deliverable")
        if deliverable:
            queryset = queryset.filter(Q(prerequisite_id=deliverable) | Q(dependent_id=deliverable))
        work_order = number(params_, "work_order")
        if work_order:
            queryset = queryset.filter(Q(prerequisite__work_order_id=work_order) | Q(dependent__work_order_id=work_order))
        department = number(params_, "department")
        if department:
            queryset = queryset.filter(Q(prerequisite__work_order__department_id=department)
                                       | Q(dependent__work_order__department_id=department))
        state = params_.get("state")
        if state == "waiting":
            queryset = queryset.filter(link_type="blocks", released_at__isnull=True)
        elif state == "released":
            queryset = queryset.filter(link_type="blocks", released_at__isnull=False)
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(request=s.DependencyCreateSerializer, responses=s.DependencyLinkSerializer,
                   summary="A Head of an involved department creates an active link (members: /dependency-proposals/)")
    def create(self, request):
        serializer = s.DependencyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not data.get("prerequisite") or not data.get("dependent"):
            raise ValidationError({"prerequisite": ["Choose both prerequisite and dependent Deliverables."]})
        # SEC-H14: Require Head of the DEPENDENT department (prevents foreign dept unilaterally blocking another team).
        dep_dept_id = data["dependent"].work_order.department_id
        if not self.access.heads(dep_dept_id):
            raise PermissionDenied("Only a Head of the dependent department creates a blocking dependency; propose it instead.")
        link = dependencies.create(request.user, data["prerequisite"], data["dependent"], data["link_type"],
                                   data["release_condition"], data.get("release_milestone"), data["reason"])
        return self.done(link, code=status.HTTP_201_CREATED)

    def involved(self, link):
        # SEC-H14: Canceling or manually releasing a dependency requires Head of the dependent department.
        if not self.access.heads(link.dependent.work_order.department_id):
            raise PermissionDenied("Only a Head of the dependent department may do this.")

    @extend_schema(request=s.WorkReasonSerializer, responses=s.DependencyLinkSerializer, summary="Cancel the link")
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        link = self.get_object()
        self.involved(link)
        return self.done(dependencies.cancel(request.user, link, request.data.get("reason", "")))

    @extend_schema(request=s.WorkReasonSerializer, responses=s.DependencyLinkSerializer,
                   summary="Permanent manual release (Head, reason required, never revoked)")
    @action(detail=True, methods=["post"], url_path="manual-release")
    def manual_release(self, request, pk=None):
        link = self.get_object()
        self.involved(link)
        return self.done(dependencies.manual_release(request.user, link, request.data.get("reason", "")))

    @extend_schema(
        responses=s.ManualReleaseAuditSerializer(many=True),
        summary="Audit records for manual release(s) on this dependency link",
    )
    @action(detail=True, url_path="manual-release-audit", pagination_class=None)
    def manual_release_audit(self, request, pk=None):
        link = self.get_object()
        rows = link.manual_releases.select_related("released_by")
        return Response(s.ManualReleaseAuditSerializer(rows, many=True).data)


class DependencyProposalViewSet(Base, mixins.ListModelMixin):
    serializer_class = s.DependencyProposalSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return DependencyProposal.objects.none()
        queryset = DependencyProposal.objects.select_related(
            "proposed_prerequisite__work_order", "proposed_dependent__work_order", "proposed_by", "decided_by"
        )
        if self.access.is_admin:
            return queryset
        units = self.access.led_unit_ids
        return queryset.filter(
            Q(proposed_by=self.request.user) | Q(proposed_prerequisite__work_order__department_id__in=units)
            | Q(proposed_dependent__work_order__department_id__in=units)
        )

    @extend_schema(parameters=params("status"), summary="Dependency proposals: mine, and those a Head of mine may decide (status=pending_review…)")
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        if request.query_params.get("status"):
            queryset = queryset.filter(status__in=request.query_params["status"].split(","))
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(request=s.DependencyCreateSerializer, responses=s.DependencyProposalSerializer,
                   summary="Propose adding, removing, or changing a dependency (any member); an involved Head decides")
    def create(self, request):
        serializer = s.DependencyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        prop_action = data.get("action", DepProposalAction.ADD)
        dep_link = data.get("dependency_link")
        prereq = data.get("prerequisite") or (dep_link.prerequisite if dep_link else None)
        dep = data.get("dependent") or (dep_link.dependent if dep_link else None)
        for deliverable in (prereq, dep):
            if deliverable is None or not self.access.sees_deliverable(deliverable):
                raise PermissionDenied()
        proposal = dependencies.propose(
            request.user, prereq, dep, data["link_type"], data["release_condition"],
            data.get("release_milestone"), data["reason"], action=prop_action, dependency_link=dep_link,
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=proposal.pk)).data, status=status.HTTP_201_CREATED)

    def decide(self, request, approve):
        proposal = self.get_object()
        if not self.access.heads_any(proposal.proposed_prerequisite.work_order.department_id,
                                     proposal.proposed_dependent.work_order.department_id):
            raise PermissionDenied("Only a Head of an involved department decides.")
        dependencies.decide(request.user, proposal, approve, request.data.get("note", ""))
        return Response(self.get_serializer(self.get_queryset().get(pk=proposal.pk)).data)

    @extend_schema(request=s.WorkNoteSerializer, responses=s.DependencyProposalSerializer)
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self.decide(request, True)

    @extend_schema(request=s.WorkNoteSerializer, responses=s.DependencyProposalSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self.decide(request, False)


class ReliefViewSet(Base):
    queryset = ReliefInterval.objects.select_related("deliverable__work_order", "dependency_link", "blocker")

    @extend_schema(request=s.ReliefDecisionSerializer, responses=s.ReliefIntervalSerializer,
                   summary="The Head approves the verified period (all or nothing) or rejects the claim")
    @action(detail=True, methods=["post"])
    def decide(self, request, pk=None):
        interval = self.get_object()
        self.access.require_head(interval.deliverable.work_order.department_id,
                                 "Only the Head of Department approves deadline relief.")
        # SEC-M05 Separation of Duties: a Head assigned to the Deliverable or who claimed the relief cannot self-approve.
        if not request.user.is_superuser and (
            interval.claimed_by_id == request.user.pk
            or self.access.is_assigned(interval.deliverable)
        ):
            raise PermissionDenied("You cannot decide deadline relief on a Deliverable you are assigned to or claimed.")
        serializer = s.ReliefDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["approve"]:
            interval = dependencies.approve_relief(request.user, interval, data["approved_start"], data["approved_end"],
                                                   data["note"])
        else:
            interval = dependencies.reject_relief(request.user, interval, data["note"])
        return Response(s.ReliefIntervalSerializer(interval).data)


# --- Blockers ---


class BlockerViewSet(Base, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    queryset = Blocker.objects.all()
    serializer_class = s.WorkBlockerSerializer
    detail_serializer = s.WorkBlockerSerializer

    def get_queryset(self):
        qs = blockers_queryset()
        if getattr(self, "swagger_fake_view", False):
            return qs.none()
        if self.access.is_admin:
            return qs
        # SEC-H12: Hide blockers attached to private unapproved proposals of other users.
        visible_wos = self.access.visible_work_orders(WorkOrder.objects.all()).values("pk")
        visible_dels = self.access.visible_deliverables(Deliverable.objects.all()).values("pk")
        return qs.filter(
            (Q(deliverable__isnull=True) | Q(deliverable_id__in=visible_dels))
            & (Q(work_order__isnull=True) | Q(work_order_id__in=visible_wos))
        )

    @extend_schema(parameters=BLOCKER_FILTERS, summary="Blockers (filters: status, deliverable, work_order, department, mine=1)")
    def list(self, request, *args, **kwargs):
        params_ = request.query_params
        queryset = self.get_queryset()
        if params_.get("status"):
            queryset = queryset.filter(status__in=params_["status"].split(","))
        for name, field in (("deliverable", "deliverable_id"), ("work_order", "work_order_id"),
                            ("department", "work_order__department_id")):
            value = number(params_, name)
            if value:
                queryset = queryset.filter(**{field: value})
        if params_.get("mine"):
            queryset = queryset.filter(
                Q(reported_by=request.user) | Q(resolver=request.user)
                | Q(deliverable__assignments__member=request.user, deliverable__assignments__is_active=True)
            ).distinct()
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(request=s.WorkBlockerWriteSerializer, responses=s.WorkBlockerSerializer, summary="Report a blocker (assigned members or department Head)")
    def create(self, request):
        serializer = s.WorkBlockerWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = {key: value for key, value in serializer.validated_data.items() if value is not None}
        if data.get("deliverable") is not None:
            target = data["deliverable"]
            # SEC-H14: Only assigned members or the department Head may report a blocker that alters execution state.
            if not self.access.works_on(target):
                raise PermissionDenied("Only assigned members or the department Head may report a blocker on this Deliverable.")
        elif data.get("work_order") is not None:
            wo = data["work_order"]
            if not (self.access.heads(wo.department_id) or wo.coordinator_id == request.user.pk or wo.proposed_by_id == request.user.pk):
                raise PermissionDenied("Only the department Head or Work Order coordinator may report a Work Order blocker.")
        else:
            raise ValidationError({"deliverable": ["Choose a Deliverable or Work Order."]})
        return self.done(blockers.report(request.user, data), code=status.HTTP_201_CREATED)

    def department(self, blocker):
        return (blocker.deliverable.work_order if blocker.deliverable_id else blocker.work_order).department_id

    @extend_schema(request=s.WorkBlockerUpdateSerializer, responses=s.WorkBlockerSerializer)
    def partial_update(self, request, pk=None):
        blocker = self.get_object()
        head = self.access.heads(self.department(blocker))
        if not (head or blocker.reported_by_id == request.user.pk):
            raise PermissionDenied()
        serializer = s.WorkBlockerUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        if not head and set(data) - {"description", "required_action", "severity", "impact", "origin"}:
            raise PermissionDenied("Only the Head assigns the resolver and the responsible unit.")
        return self.done(blockers.update(request.user, blocker, data))

    @extend_schema(request=s.WorkNoteSerializer, responses=s.WorkBlockerSerializer, summary="Resolve (terminal; note required)")
    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        blocker = self.get_object()
        if not (self.access.heads(self.department(blocker)) or blocker.resolver_id == request.user.pk):
            raise PermissionDenied("Only its resolver or the Head resolves it.")
        return self.done(blockers.resolve(request.user, blocker, request.data.get("note", "")))

    @extend_schema(request=s.WorkReasonSerializer, responses=s.WorkBlockerSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        blocker = self.get_object()
        if not (self.access.heads(self.department(blocker)) or blocker.reported_by_id == request.user.pk):
            raise PermissionDenied()
        return self.done(blockers.cancel(request.user, blocker, request.data.get("reason", "")))

    @extend_schema(request=s.ImpactSerializer, responses=s.WorkBlockerSerializer,
                   summary="The Head validates the blocker's real impact on delivery (before any relief)")
    @action(detail=True, methods=["post"], url_path="validate-impact")
    def validate_impact(self, request, pk=None):
        blocker = self.get_object()
        self.access.require_head(self.department(blocker))
        # SEC-M05 Separation of Duties: a Head who reported the blocker or is assigned to the Deliverable cannot self-validate impact.
        if not request.user.is_superuser and (
            blocker.reported_by_id == request.user.pk
            or (blocker.deliverable_id is not None and self.access.is_assigned(blocker.deliverable))
        ):
            raise PermissionDenied("You cannot validate the impact of a blocker you reported or on your own Deliverable.")
        serializer = s.ImpactSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        blockers.validate_impact(
            request.user, blocker, data["impact_confirmed"], data["impact_note"],
            relief_approved=data["relief_approved"], relief_days=data["relief_days"],
            **{name: data[name] for name in ("known_since",) if name in data},
        )
        return self.done(blocker)

    @extend_schema(
        request=s.BlockerInvolvementWriteSerializer,
        responses=s.WorkBlockerSerializer,
        summary="Add or update a member's involvement on an open blocker (Head)",
    )
    @action(detail=True, methods=["post"], url_path="involvement")
    def involvement(self, request, pk=None):
        blocker = self.get_object()
        self.access.require_head(self.department(blocker))
        serializer = s.BlockerInvolvementWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        blockers.add_involvement(request.user, blocker, data["member"], data["involvement_role"], data["note"])
        return self.done(blocker, code=status.HTTP_201_CREATED)

    @extend_schema(
        parameters=[OpenApiParameter("member_id", int, OpenApiParameter.PATH)],
        responses=s.WorkBlockerSerializer,
        summary="Remove a member's involvement from an open blocker (Head)",
    )
    @action(detail=True, methods=["delete"], url_path=r"involvement/(?P<member_id>\d+)")
    def remove_involvement(self, request, pk=None, member_id=None):
        blocker = self.get_object()
        self.access.require_head(self.department(blocker))
        blockers.remove_involvement(request.user, blocker, int(member_id))
        return self.done(blocker)


# --- Proposals inbox, dashboard, reports, search, global operational activity ---


class ProposalsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=s.ProposalsInboxSerializer, summary="Proposals: those awaiting my decision (Heads) and mine")
    def get(self, request):
        access = access_for(request)
        context = {"request": request}
        pending = ProposalStatus.PENDING_REVIEW
        wo_cls = _wo_list_serializer(access)
        del_cls = _del_list_serializer(access)
        work_order_qs = WorkOrder.objects.select_related(
            "department", "project", "subsystem", "coordinator", "proposed_by", "season", "small_job"
        ).prefetch_related("deliverables")
        deliverable_qs = Deliverable.objects.select_related(*DELIVERABLE_LIST).prefetch_related(ASSIGNMENTS)
        to_decide_wo = work_order_qs.filter(proposal_status=pending).exclude(proposed_by=request.user)
        to_decide_del = deliverable_qs.filter(proposal_status=pending).exclude(proposed_by=request.user)
        to_decide_dep = DependencyProposal.objects.filter(status=pending).exclude(proposed_by=request.user)
        if not access.is_admin:
            units = access.led_unit_ids
            to_decide_wo = to_decide_wo.filter(department_id__in=units)
            to_decide_del = to_decide_del.filter(work_order__department_id__in=units)
            to_decide_dep = to_decide_dep.filter(Q(proposed_prerequisite__work_order__department_id__in=units)
                                                 | Q(proposed_dependent__work_order__department_id__in=units))
        to_decide_dep = to_decide_dep.select_related("proposed_prerequisite__work_order", "proposed_dependent__work_order",
                                                     "proposed_by")
        mine_dep = DependencyProposal.objects.filter(proposed_by=request.user).select_related(
            "proposed_prerequisite__work_order", "proposed_dependent__work_order", "proposed_by", "decided_by"
        )[:50]
        return Response({
            "to_decide": {
                "work_orders": wo_cls(to_decide_wo, many=True, context=context).data,
                "deliverables": del_cls(to_decide_del, many=True, context=context).data,
                "dependencies": s.DependencyProposalSerializer(to_decide_dep, many=True, context=context).data,
            },
            "mine": {
                "work_orders": wo_cls(
                    work_order_qs.filter(proposed_by=request.user).order_by("-created_at")[:50], many=True, context=context
                ).data,
                "deliverables": del_cls(
                    deliverable_qs.filter(proposed_by=request.user).order_by("-created_at")[:50], many=True, context=context
                ).data,
                "dependencies": s.DependencyProposalSerializer(mine_dep, many=True, context=context).data,
            },
        })


def open_deliverables(queryset):
    return queryset.exclude(status__in=(DeliverableStatus.CANCELLED, DeliverableStatus.VALIDATED)).exclude(
        proposal_status__in=NOT_OFFICIAL
    )


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=params(ints=("department",)),
        responses=s.WorkDashboardSerializer,
        summary="My work, and for a Head the department's decisions and risks (guide §5)",
    )
    def get(self, request):
        access = access_for(request)
        context = {"request": request}
        del_cls = _del_list_serializer(access)
        today = timezone.localdate()
        soon = today + timedelta(days=7)
        mine = open_deliverables(
            Deliverable.objects.filter(assignments__member=request.user, assignments__is_active=True)
        ).select_related(*DELIVERABLE_LIST).prefetch_related(ASSIGNMENTS).distinct().order_by("original_deadline", "pk")
        mine = list(mine)

        def deadline(item):
            return item.effective_deadline or item.original_deadline

        member = {
            "cards": {
                "active": len(mine),
                "due_soon": sum(1 for item in mine if deadline(item) and today <= deadline(item) <= soon),
                "overdue": sum(1 for item in mine if deadline(item) and deadline(item) < today
                               and item.status != DeliverableStatus.SUBMITTED),
                "waiting": sum(1 for item in mine if item.dep_state == DependencyState.WAITING),
                "revision_requested": sum(1 for item in mine if item.status == DeliverableStatus.REVISION_REQUESTED),
                "blockers": Blocker.objects.filter(status=BlockerStatus.OPEN).filter(
                    Q(reported_by=request.user) | Q(deliverable__in=[item.pk for item in mine])
                ).distinct().count(),
                "validated": Deliverable.objects.filter(
                    assignments__member=request.user, status=DeliverableStatus.VALIDATED
                ).distinct().count(),
            },
            "deliverables": del_cls(mine, many=True, context=context).data,
            "recent": s.ActivitySerializer(
                visible_activity(access, ActivityLog.objects.filter(deliverable__in=[item.pk for item in mine]))
                .select_related("actor", "work_order")[:15], many=True, context=context,
            ).data,
        }
        result = {"member": member, "head": None}
        if access.is_head:
            scope = Q() if access.is_admin else Q(work_order__department_id__in=access.led_unit_ids)
            wo_scope = Q() if access.is_admin else Q(department_id__in=access.led_unit_ids)
            department = number(request.query_params, "department")
            if department:
                access.require_head(department)
                scope, wo_scope = Q(work_order__department_id=department), Q(department_id=department)
            deliverables_ = open_deliverables(Deliverable.objects.filter(scope)).select_related(*DELIVERABLE_LIST)
            deliverables_ = list(deliverables_.prefetch_related(ASSIGNMENTS))
            workload = Counter()
            for item in deliverables_:
                for assignment in item.assignments.all():
                    if assignment.is_active:
                        workload[(assignment.member_id, str(assignment.member))] += 1
            pending = ProposalStatus.PENDING_REVIEW
            result["head"] = {
                "cards": {
                    "active_work_orders": WorkOrder.objects.filter(wo_scope, status__in=(
                        WorkOrderStatus.ACTIVE, WorkOrderStatus.IN_PROGRESS)).count(),
                    "active_deliverables": len(deliverables_),
                    "wo_proposals": WorkOrder.objects.filter(wo_scope, proposal_status=pending).exclude(
                        proposed_by=request.user).count(),
                    "deliverable_proposals": Deliverable.objects.filter(scope, proposal_status=pending).exclude(
                        proposed_by=request.user).count(),
                    "to_review": sum(1 for item in deliverables_ if item.status == DeliverableStatus.SUBMITTED),
                    "open_blockers": Blocker.objects.filter(status=BlockerStatus.OPEN).filter(
                        Q(work_order__in=WorkOrder.objects.filter(wo_scope))).count(),
                    "relief_claims": ReliefInterval.objects.filter(
                        status="claimed", deliverable__in=Deliverable.objects.filter(scope)).count(),
                    "attention": sum(1 for item in deliverables_ if (
                        deadline(item) and deadline(item) < today and item.status != DeliverableStatus.SUBMITTED
                    ) or item.execution_state == "fully_blocked"),
                },
                "to_review": del_cls(
                    [item for item in deliverables_ if item.status == DeliverableStatus.SUBMITTED], many=True,
                    context=context,
                ).data,
                "attention": del_cls(
                    [item for item in deliverables_ if (deadline(item) and deadline(item) < today
                                                        and item.status != DeliverableStatus.SUBMITTED)
                     or item.execution_state == "fully_blocked"][:20], many=True, context=context,
                ).data,
                "workload": [
                    {"member_id": member_id, "name": name, "open_deliverables": count}
                    for (member_id, name), count in workload.most_common()
                ],
                "high_blockers": s.WorkBlockerSerializer(
                    blockers_queryset().filter(status=BlockerStatus.OPEN, severity__in=("high", "critical")).filter(
                        Q(work_order__in=WorkOrder.objects.filter(wo_scope)))[:10], many=True, context=context,
                ).data,
            }
        return Response(result)


class ReportView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=params(ints=("season", "department", "project")),
        responses=s.OperationalReportSerializer,
        summary="Operational report: progress by level, counts, overdue work, workload. No scoring.",
    )
    def get(self, request):
        access = access_for(request)
        del_cls = _del_list_serializer(access)
        params_ = request.query_params
        work_orders_ = progress.official_work_orders().select_related("department", "project")
        for name in ("season", "department", "project"):
            value = number(params_, name)
            if value:
                work_orders_ = work_orders_.filter(**{f"{name}_id": value})
        work_orders_ = list(work_orders_.prefetch_related(Prefetch("deliverables", queryset=Deliverable.objects.prefetch_related(ASSIGNMENTS))))
        today = timezone.localdate()
        departments = {}
        for work_order in work_orders_:
            departments.setdefault(work_order.department, []).append(work_order)
        deliverables_ = [item for wo in work_orders_ for item in wo.deliverables.all() if item.is_active]
        workload = Counter()
        for item in deliverables_:
            if item.status in (DeliverableStatus.VALIDATED, DeliverableStatus.CANCELLED):
                continue
            for assignment in item.assignments.all():
                if assignment.is_active:
                    workload[(assignment.member_id, str(assignment.member))] += 1
        overdue = [
            item for item in deliverables_
            if item.status not in (DeliverableStatus.VALIDATED, DeliverableStatus.SUBMITTED)
            and (item.effective_deadline or item.original_deadline)
            and (item.effective_deadline or item.original_deadline) < today
        ]
        context = {"request": request}
        return Response({
            "work_orders_by_status": Counter(wo.status for wo in work_orders_),
            "deliverables_by_status": Counter(item.status for item in deliverables_),
            "departments": [
                {**OrgUnitSummarySerializer(unit).data, "progress": as_float(progress.department_progress(items)),
                 "work_orders": len(items)}
                for unit, items in sorted(departments.items(), key=lambda pair: pair[0].name)
            ],
            "work_orders": [
                {"id": wo.pk, "code": wo.code, "title": wo.title, "status": wo.status, "department": wo.department.name,
                 "progress": as_float(progress.work_order_progress(wo)),
                 # Absent, not null, for whoever does not see the budget (guide §2.1).
                 **({"budget_tier": wo.budget_tier} if access.sees_budget(wo.department_id) else {})}
                for wo in work_orders_
            ],
            "overdue": del_cls(
                Deliverable.objects.filter(pk__in=[item.pk for item in overdue]).select_related(*DELIVERABLE_LIST)
                .prefetch_related(ASSIGNMENTS), many=True, context=context,
            ).data,
            "waiting": DependencyLink.objects.filter(
                link_status=LinkStatus.ACTIVE, link_type="blocks", released_at__isnull=True,
                dependent__in=[item.pk for item in deliverables_],
            ).count(),
            "workload": [
                {"member_id": member_id, "name": name, "open_deliverables": count}
                for (member_id, name), count in workload.most_common()
            ],
        })


class SearchView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("q", str, description="Search query (minimum 2 characters).")],
        responses=s.WorkSearchResultsSerializer,
        summary="Search the accessible Work Orders, Deliverables, Milestones and blockers",
    )
    def get(self, request):
        access = access_for(request)
        words = (request.query_params.get("q") or "").strip()
        if len(words) < 2:
            return Response({"work_orders": [], "deliverables": [], "milestones": [], "blockers": []})
        work_orders_ = access.visible_work_orders(WorkOrder.objects.filter(Q(title__icontains=words) | Q(code__icontains=words)))
        deliverables_ = access.visible_deliverables(
            Deliverable.objects.filter(Q(title__icontains=words) | Q(code__icontains=words)).select_related("work_order")
        )
        # The one with this exact code first: it must not be lost among the ten shown ("D-1" also matches "D-10").
        exact_first = Case(When(code__iexact=words, then=Value(0)), default=Value(1))
        work_orders_ = work_orders_.order_by(exact_first, *WorkOrder._meta.ordering)
        deliverables_ = deliverables_.order_by(exact_first, *Deliverable._meta.ordering)
        milestones = Milestone.objects.filter(title__icontains=words, is_cancelled=False).select_related("deliverable__work_order")
        found_blockers = Blocker.objects.filter(description__icontains=words).select_related(
            "deliverable__work_order", "work_order"
        )
        visible_found_blockers = [
            b for b in found_blockers
            if (b.deliverable is not None and access.sees_deliverable(b.deliverable))
            or (b.deliverable is None and b.work_order is not None and access.sees_work_order(b.work_order))
        ]
        return Response({
            "work_orders": [{"id": wo.pk, "code": wo.code, "title": wo.title, "status": wo.status} for wo in work_orders_[:10]],
            "deliverables": [{"id": d.pk, "code": d.code, "title": d.title, "status": d.status} for d in deliverables_[:10]],
            "milestones": [
                {"id": m.pk, "title": m.title, "deliverable": m.deliverable_id, "is_completed": m.is_completed}
                for m in milestones[:10] if access.sees_deliverable(m.deliverable)
            ],
            "blockers": [
                {"id": b.pk, "description": b.description[:120], "status": b.status,
                 "deliverable": b.deliverable_id, "work_order": b.work_order_id}
                for b in visible_found_blockers[:10]
            ],
        })


class GlobalActivityView(Base, mixins.ListModelMixin):
    """Global operational activity feed with strict confidential ranking-key scrubbing."""

    serializer_class = s.ActivitySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ActivityLog.objects.none()
        qs = visible_activity(self.access, ActivityLog.objects.select_related("actor", "work_order", "deliverable__work_order"))
        # SEC-H12: Hide activity belonging to private unapproved WO OR Deliverable proposals of other users.
        if not self.access.is_admin:
            qs = qs.filter(
                (
                    Q(work_order__isnull=True)
                    | Q(work_order__proposal_status__isnull=True)
                    | Q(work_order__proposal_status=ProposalStatus.APPROVED)
                    | Q(work_order__proposed_by=self.request.user)
                    | Q(work_order__department_id__in=self.access.led_unit_ids)
                )
                & (
                    Q(deliverable__isnull=True)
                    | Q(deliverable__proposal_status__isnull=True)
                    | Q(deliverable__proposal_status=ProposalStatus.APPROVED)
                    | Q(deliverable__proposed_by=self.request.user)
                    | Q(deliverable__work_order__department_id__in=self.access.led_unit_ids)
                )
            )
        return qs

    @extend_schema(
        parameters=ACTIVITY_FILTERS,
        summary="Global operational activity feed (confidential budget/ranking keys scrubbed for members)",
    )
    def list(self, request, *args, **kwargs):
        params_ = request.query_params
        qs = self.get_queryset()
        if params_.get("entity_type"):
            qs = qs.filter(entity_type=params_["entity_type"])
        if params_.get("action"):
            qs = qs.filter(action=params_["action"])
        for name in ("deliverable", "work_order"):
            val = number(params_, name)
            if val:
                qs = qs.filter(**{f"{name}_id": val})
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)
