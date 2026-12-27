"""Unified DRF views for apps.subsystems (Phase 3 full engine + 100% backward compatibility)."""
from __future__ import annotations

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.communication import notify
from apps.members.models import Member
from apps.projects.access import work_access_for
from apps.projects.models import Project
from apps.task_management.services import figures

from .models import (
    LifecycleStep,
    MemberSubsystem,
    Subsystem,
    SubsystemStatus,
    SubsystemStatusHistory,
    SubsystemStatusSource,
    SubsystemStepProgress,
)
from .permissions import (
    IsClubSystemAdmin,
    IsSubsystemManager,
    IsSubsystemStatusEditor,
    SubsystemPermission,
    can_manage_subsystem_dept,
)
from .serializers import (
    LifecycleStepCreateSerializer,
    LifecycleStepSerializer,
    LifecycleStepUpdateSerializer,
    MemberSubsystemAssignSerializer,
    MemberSubsystemHistoryEntrySerializer,
    MemberSubsystemHistoryResponseSerializer,
    MemberSubsystemSerializer,
    MemberSubsystemTransitionResponseSerializer,
    MemberSubsystemTransitionSerializer,
    MemberSubsystemUnassignSerializer,
    MemberSubsystemUpdateSerializer,
    StepUpdateSerializer,
    SubsystemCloneBlueprintResponseSerializer,
    SubsystemCloneBlueprintSerializer,
    SubsystemCreateSerializer,
    SubsystemCustomLifecycleStepCreateSerializer,
    SubsystemCustomStepCreatedSerializer,
    SubsystemDetailSerializer,
    SubsystemLifecycleStepsSetSerializer,
    SubsystemSerializer,
    SubsystemStatusChangeResponseSerializer,
    SubsystemStatusChangeSerializer,
    SubsystemStatusHistorySerializer,
    SubsystemStepToggleResponseSerializer,
    SubsystemStepToggleSerializer,
    SubsystemStepsConfigResponseSerializer,
    SubsystemTreeNodeSerializer,
    SubsystemUpdateSerializer,
    member_display_name,
    serialize_progress_row,
    steps_for,
    waiting_for,
    waiting_for_progress_row,
)
from .services import LifecycleService, MemberSubsystemService, SubsystemService


def _raise_drf_error(exc: Exception) -> None:
    if isinstance(exc, DjangoPermissionDenied):
        raise PermissionDenied(str(exc)) from exc
    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            raise ValidationError(exc.message_dict) from exc
        raise ValidationError({"detail": exc.messages}) from exc
    raise exc


def _parse_bool(raw: str | None) -> bool | None:
    if raw is None or raw == "":
        return None
    low = raw.strip().lower()
    if low in ("1", "true", "yes"):
        return True
    if low in ("0", "false", "no"):
        return False
    return None


def _parse_int(raw: str, param_name: str) -> int:
    if not raw.isdigit():
        raise ValidationError({param_name: _("A number is expected.")})
    return int(raw)


def _base_subsystem_queryset():
    return (
        Subsystem.objects.select_related(
            "project", "project__parent_project", "org_unit", "parent_subsystem"
        )
        .prefetch_related(
            Prefetch(
                "member_assignments",
                queryset=MemberSubsystem.objects.select_related("member", "subsystem").order_by(
                    "member__last_name", "member__first_name"
                ),
            ),
            Prefetch(
                "step_progress",
                queryset=SubsystemStepProgress.objects.select_related(
                    "lifecycle_step", "validated_by"
                ).order_by("step_order", "id"),
            ),
        )
        .annotate(
            annotated_active_members_count=Count(
                "member_assignments",
                filter=Q(member_assignments__end_date__isnull=True),
                distinct=True,
            ),
            annotated_children_count=Count("children", distinct=True),
        )
    )


def _build_detail_context(subsystem: Subsystem, request, lifecycle_steps=None) -> dict:
    children = list(
        Subsystem.objects.filter(parent_subsystem=subsystem)
        .select_related("project", "org_unit")
        .annotate(
            annotated_active_members_count=Count(
                "member_assignments",
                filter=Q(member_assignments__end_date__isnull=True),
                distinct=True,
            )
        )
        .order_by("name")
    )
    progress_map = SubsystemService.compute_progress_map([subsystem] + children)
    children_data = []
    for child in children:
        prog = progress_map.get(
            child.id, {"completed_steps": 0, "total_steps": 0, "progress_pct": 0.0}
        )
        children_data.append(
            {
                "id": child.id,
                "code": child.code,
                "name": child.name,
                "status": child.status,
                "completed_steps": prog["completed_steps"],
                "total_steps": prog["total_steps"],
                "progress_pct": prog["progress_pct"],
                "active_members_count": child.annotated_active_members_count,
            }
        )

    counts = {
        "children_count": len(children),
        "documents_count": subsystem.documents.count() if hasattr(subsystem, "documents") else 0,
        "parts_count": subsystem.parts.count() if hasattr(subsystem, "parts") else 0,
        "purchase_requests_count": (
            subsystem.purchase_requests.count() if hasattr(subsystem, "purchase_requests") else 0
        ),
        "deliverables_count": figures.official_deliverables().filter(subsystem=subsystem).count(),
        "telemetry_sessions_count": (
            subsystem.telemetry_sessions.count() if hasattr(subsystem, "telemetry_sessions") else 0
        ),
    }

    if lifecycle_steps is None:
        lifecycle_steps = list(
            LifecycleStep.objects.filter(project__isnull=True).order_by("step_order", "id")
        )

    return {
        "request": request,
        "lifecycle_steps": lifecycle_steps,
        "progress_map": progress_map,
        "children_data": children_data,
        "counts": counts,
    }


# ------------------------------------------------------------------
# 1. Global Lifecycle Step Catalog
# ------------------------------------------------------------------


@extend_schema(summary="The engineering lifecycle steps, in order (global template catalog)")
class LifecycleStepListView(generics.ListAPIView):
    """Legacy read-only endpoint GET /api/lifecycle-steps/ (global steps in order)."""

    serializer_class = LifecycleStepSerializer
    pagination_class = None

    def get_queryset(self):
        return LifecycleStep.objects.filter(project__isnull=True).order_by("step_order", "id")


class LifecycleStepCatalogView(APIView):
    """
    GET  /api/subsystems/lifecycle-steps/ — list global template steps (or + project custom steps via ?project=<id>).
    POST /api/subsystems/lifecycle-steps/ — create a new global default template step (Club System Admin only).
    """

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsClubSystemAdmin()]
        return [IsAuthenticated()]

    @extend_schema(
        summary="List global lifecycle template steps (optionally including a project's custom steps)",
        parameters=[
            OpenApiParameter("project", int, description="Include custom lifecycle steps owned by this project."),
        ],
        responses=LifecycleStepSerializer(many=True),
    )
    def get(self, request):
        raw_proj = (request.query_params.get("project") or "").strip()
        if raw_proj:
            proj_id = _parse_int(raw_proj, "project")
            proj = get_object_or_404(Project, pk=proj_id)
            steps = LifecycleService.available_steps_for_project(proj)
        else:
            steps = LifecycleService.default_template_steps()
        return Response(LifecycleStepSerializer(steps, many=True).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Create a new global default lifecycle template step (Club System Admin only)",
        request=LifecycleStepCreateSerializer,
        responses={201: LifecycleStepSerializer},
    )
    def post(self, request):
        inp = LifecycleStepCreateSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        try:
            step = LifecycleService.create_step(request.user, inp.validated_data)
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        return Response(LifecycleStepSerializer(step).data, status=status.HTTP_201_CREATED)


class LifecycleStepDetailView(APIView):
    """
    GET    /api/subsystems/lifecycle-steps/{id}/ — retrieve step details.
    PATCH  /api/subsystems/lifecycle-steps/{id}/ — edit step (Club System Admin only).
    DELETE /api/subsystems/lifecycle-steps/{id}/ — safe delete step if unused (Club System Admin only).
    """

    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsClubSystemAdmin()]
        return [IsAuthenticated()]

    @extend_schema(summary="Retrieve a lifecycle step", responses=LifecycleStepSerializer)
    def get(self, request, pk):
        step = get_object_or_404(LifecycleStep, pk=pk)
        return Response(LifecycleStepSerializer(step).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update a lifecycle step (Club System Admin only)",
        request=LifecycleStepUpdateSerializer,
        responses=LifecycleStepSerializer,
    )
    def patch(self, request, pk):
        step = get_object_or_404(LifecycleStep, pk=pk)
        inp = LifecycleStepUpdateSerializer(data=request.data, partial=True)
        inp.is_valid(raise_exception=True)
        try:
            step = LifecycleService.update_step(request.user, step.pk, inp.validated_data)
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        return Response(LifecycleStepSerializer(step).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Safely delete an unused lifecycle step (Club System Admin only)",
        responses={204: None},
    )
    def delete(self, request, pk):
        step = get_object_or_404(LifecycleStep, pk=pk)
        try:
            LifecycleService.delete_step(request.user, step.pk)
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------
# 2. Subsystems Tree, My Subsystems, Clone Blueprint
# ------------------------------------------------------------------


class SubsystemTreeView(APIView):
    """GET /api/subsystems/tree/ — nested hierarchy tree with rolled-up progress and member counts."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Nested subsystem hierarchy tree with rolled-up progress and member counts",
        parameters=[
            OpenApiParameter("project", int, description="Filter by project ID (rolls up child Parts for Programs unless direct_only=true)."),
            OpenApiParameter("org_unit", int, description="Filter by technical department ID."),
            OpenApiParameter("direct_only", bool, description="Disable Program rollup to child Parts."),
        ],
        responses=SubsystemTreeNodeSerializer(many=True),
    )
    def get(self, request):
        params = request.query_params
        project_id = _parse_int(params["project"], "project") if params.get("project") else None
        org_unit_id = _parse_int(params["org_unit"], "org_unit") if params.get("org_unit") else None
        direct_only = _parse_bool(params.get("direct_only")) is True
        if project_id is not None and not direct_only:
            child_ids = list(
                Project.objects.filter(parent_project_id=project_id).values_list("id", flat=True)
            )
            if child_ids:
                tree = SubsystemService.build_tree(
                    project_ids=[project_id, *child_ids], org_unit_id=org_unit_id
                )
                return Response(tree, status=status.HTTP_200_OK)
        tree = SubsystemService.build_tree(project_id=project_id, org_unit_id=org_unit_id)
        return Response(tree, status=status.HTTP_200_OK)


class MySubsystemsView(APIView):
    """GET /api/subsystems/my-subsystems/ — subsystems actively assigned to the authenticated engineer."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Subsystems currently assigned to the logged-in engineer",
        parameters=[
            OpenApiParameter(
                "include_complete",
                bool,
                description="Include subsystems whose status is 'complete' (default false).",
            ),
        ],
        responses=SubsystemSerializer(many=True),
    )
    def get(self, request):
        include_complete = _parse_bool(request.query_params.get("include_complete")) is True
        qs = _base_subsystem_queryset().filter(
            member_assignments__member=request.user,
            member_assignments__end_date__isnull=True,
        )
        if not include_complete:
            qs = qs.exclude(status=SubsystemStatus.COMPLETE)
        subs = list(qs.distinct().order_by("project__name", "name"))
        progress_map = SubsystemService.compute_progress_map(subs)
        global_steps = list(
            LifecycleStep.objects.filter(project__isnull=True).order_by("step_order", "id")
        )
        serializer = SubsystemSerializer(
            subs,
            many=True,
            context={
                "request": request,
                "lifecycle_steps": global_steps,
                "progress_map": progress_map,
            },
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class SubsystemCloneBlueprintView(APIView):
    """POST /api/subsystems/clone-blueprint/ — clone subsystems from a source project into a target project."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Clone blueprint subsystems from a source project into a target technical project",
        request=SubsystemCloneBlueprintSerializer,
        responses={201: SubsystemCloneBlueprintResponseSerializer},
    )
    def post(self, request):
        inp = SubsystemCloneBlueprintSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        v = inp.validated_data
        try:
            cloned = SubsystemService.clone_from_project(
                actor=request.user,
                source_project_id=v["source_project_id"],
                target_project_id=v["target_project_id"],
                source_subsystem_ids=v.get("source_subsystem_ids"),
                org_unit_mapping=v.get("org_unit_mapping") or {},
                include_members=v.get("include_members", False),
                code_prefix=(v.get("code_prefix") or "").strip() or None,
                lifecycle_steps=v.get("lifecycle_steps"),
            )
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)

        cloned_ids = [s.id for s in cloned]
        hydrated_by_id = {s.id: s for s in _base_subsystem_queryset().filter(id__in=cloned_ids)}
        ordered = [hydrated_by_id[sid] for sid in cloned_ids if sid in hydrated_by_id]
        progress_map = SubsystemService.compute_progress_map(ordered)
        global_steps = list(
            LifecycleStep.objects.filter(project__isnull=True).order_by("step_order", "id")
        )
        serializer = SubsystemSerializer(
            ordered,
            many=True,
            context={
                "request": request,
                "lifecycle_steps": global_steps,
                "progress_map": progress_map,
            },
        )
        return Response(
            {
                "cloned_count": len(ordered),
                "subsystems": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )


# ------------------------------------------------------------------
# 3. Main Subsystems ViewSet (List/Create/Retrieve/Update/Delete + Legacy & Phase 3 Actions)
# ------------------------------------------------------------------


@extend_schema_view(
    list=extend_schema(
        summary="Subsystems with their lifecycle progress, rollups, and assigned members",
        parameters=[
            OpenApiParameter("project", int, description="Filter by project ID (rolls up child Parts for Programs unless direct_only=true)."),
            OpenApiParameter("project_code", str, description="Filter by project code (rolls up child Parts for Programs unless direct_only=true)."),
            OpenApiParameter("direct_only", bool, description="Return only subsystems owned directly by the project."),
            OpenApiParameter("org_unit", int, description="Filter by technical department ID."),
            OpenApiParameter("org_unit_code", str, description="Filter by technical department code."),
            OpenApiParameter("status", enum=SubsystemStatus.values, description="Filter by subsystem status."),
            OpenApiParameter("parent_subsystem", str, description="Filter by parent subsystem ID or 'null'."),
            OpenApiParameter("root_only", bool, description="Only top-level subsystems (no parent)."),
            OpenApiParameter("assigned_to", str, description="Member ID or 'me' for active assignments."),
            OpenApiParameter("search", str, description="Search in subsystem name, code, or description."),
        ],
    ),
    create=extend_schema(
        summary="Create a technical subsystem (Club Admin, owning Tech Team Admin, or Dept Head)",
        request=SubsystemCreateSerializer,
        responses={201: SubsystemDetailSerializer},
    ),
    retrieve=extend_schema(
        summary="Subsystem detail with lifecycle progress, children, active engineers, and cross-module counts",
        responses=SubsystemDetailSerializer,
    ),
    partial_update=extend_schema(
        summary="Update subsystem metadata or status (records status history automatically)",
        request=SubsystemUpdateSerializer,
        responses=SubsystemDetailSerializer,
    ),
    destroy=extend_schema(
        summary="Safely delete a subsystem (checks all PROTECT relations first)",
        responses={204: None},
    ),
)
class SubsystemViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    permission_classes = [IsAuthenticated, SubsystemPermission]

    def get_permissions(self):
        if self.action in ("create", "destroy"):
            return [IsAuthenticated(), IsSubsystemManager()]
        return [IsAuthenticated(), SubsystemPermission()]

    def get_serializer_class(self):
        if self.action in ("retrieve", "create", "partial_update", "update"):
            return SubsystemDetailSerializer
        return SubsystemSerializer

    def get_queryset(self):
        subsystems = _base_subsystem_queryset().order_by("project__name", "parent_subsystem_id", "name")
        params = self.request.query_params

        # Non-numeric project/org_unit IDs raise 400 (preserves BadQueryValuesTests).
        for name in ("project", "org_unit"):
            if params.get(name) and not params[name].isdigit():
                raise ValidationError({name: _("A number is expected.")})
        direct_only = _parse_bool(params.get("direct_only")) is True
        if params.get("project"):
            pid = int(params["project"])
            if direct_only:
                subsystems = subsystems.filter(project_id=pid)
            else:
                subsystems = subsystems.filter(Q(project_id=pid) | Q(project__parent_project_id=pid))
        if params.get("project_code"):
            pcode = params["project_code"].strip()
            if direct_only:
                subsystems = subsystems.filter(project__code=pcode)
            else:
                subsystems = subsystems.filter(
                    Q(project__code=pcode) | Q(project__parent_project__code=pcode)
                )
        if params.get("org_unit"):
            subsystems = subsystems.filter(org_unit_id=int(params["org_unit"]))
        if params.get("org_unit_code"):
            subsystems = subsystems.filter(org_unit__code=params["org_unit_code"].strip())
        if params.get("status"):
            subsystems = subsystems.filter(status=params["status"].strip())

        raw_parent = (params.get("parent_subsystem") or "").strip()
        if raw_parent:
            if raw_parent.lower() in ("null", "none"):
                subsystems = subsystems.filter(parent_subsystem__isnull=True)
            else:
                subsystems = subsystems.filter(parent_subsystem_id=_parse_int(raw_parent, "parent_subsystem"))

        if _parse_bool(params.get("root_only")) is True:
            subsystems = subsystems.filter(parent_subsystem__isnull=True)

        raw_assigned = (params.get("assigned_to") or "").strip()
        if raw_assigned:
            member_id = (
                self.request.user.pk
                if raw_assigned.lower() == "me"
                else _parse_int(raw_assigned, "assigned_to")
            )
            subsystems = subsystems.filter(
                member_assignments__member_id=member_id,
                member_assignments__end_date__isnull=True,
            ).distinct()

        search = (params.get("search") or "").strip()
        if search:
            subsystems = subsystems.filter(
                Q(name__icontains=search)
                | Q(code__icontains=search)
                | Q(description__icontains=search)
            )
        return subsystems

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if getattr(self, "swagger_fake_view", False):
            return ctx
        return {
            **ctx,
            "lifecycle_steps": list(
                LifecycleStep.objects.filter(project__isnull=True).order_by("step_order", "id")
            ),
        }

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        items = list(page) if page is not None else list(queryset)
        progress_map = SubsystemService.compute_progress_map(items)
        context = {**self.get_serializer_context(), "progress_map": progress_map}
        serializer = self.get_serializer(items, many=True, context=context)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        subsystem = self.get_object()
        ctx = _build_detail_context(subsystem, request)
        return Response(SubsystemDetailSerializer(subsystem, context=ctx).data)

    def create(self, request, *args, **kwargs):
        inp = SubsystemCreateSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        try:
            sub = SubsystemService.create(request.user, inp.validated_data)
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        sub = _base_subsystem_queryset().get(pk=sub.pk)
        ctx = _build_detail_context(sub, request)
        return Response(SubsystemDetailSerializer(sub, context=ctx).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        subsystem = self.get_object()
        inp = SubsystemUpdateSerializer(data=request.data, partial=True)
        inp.is_valid(raise_exception=True)
        data = dict(inp.validated_data)
        new_status = data.pop("status", None)
        reason = data.pop("reason", "")

        try:
            if data:
                SubsystemService.update(request.user, subsystem.pk, data)
            if new_status is not None:
                SubsystemService.change_status(
                    request.user,
                    subsystem.pk,
                    new_status,
                    reason=reason,
                    allow_noop=True,
                )
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)

        refreshed = _base_subsystem_queryset().get(pk=subsystem.pk)
        ctx = _build_detail_context(refreshed, request)
        return Response(SubsystemDetailSerializer(refreshed, context=ctx).data)

    def destroy(self, request, *args, **kwargs):
        subsystem = self.get_object()
        try:
            SubsystemService.delete(request.user, subsystem.pk)
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        summary="Tick or untick a lifecycle step of a subsystem (legacy compatible)",
        description=(
            "Members assigned to the subsystem, the project manager and the leaders of its unit tick the "
            "steps; a step that requires validation only a leader of the unit (or a club/team admin). A step "
            "placed after a validation step waits for that validation."
        ),
        parameters=[
            OpenApiParameter("id", int, OpenApiParameter.PATH),
            OpenApiParameter("step_id", int, OpenApiParameter.PATH, description="The lifecycle step."),
        ],
        request=StepUpdateSerializer,
        responses=SubsystemSerializer,
    )
    @action(detail=True, methods=["patch"], url_path=r"steps/(?P<step_id>\d+)")
    def step(self, request, pk=None, step_id=None):
        subsystem = self.get_object()
        step = get_object_or_404(LifecycleStep, pk=step_id)
        existing_rows = list(
            SubsystemStepProgress.objects.filter(subsystem=subsystem)
            .select_related("lifecycle_step")
            .order_by("step_order", "id")
        )
        all_global = list(
            LifecycleStep.objects.filter(project__isnull=True).order_by("step_order", "id")
        )
        applicable = steps_for(subsystem.project, all_global)
        existing_by_step = {r.lifecycle_step_id: r for r in existing_rows}
        row = existing_by_step.get(step.id)

        if row is not None:
            is_val = row.effective_is_validation_step
        elif step in applicable:
            is_val = bool(step.requires_validation or step.is_validation_step)
        else:
            raise ValidationError({"step": _("This step does not apply to this project.")})

        access = work_access_for(request)
        is_mgr = can_manage_subsystem_dept(request.user, subsystem.org_unit_id)
        if is_val:
            # SEC-M12: Align legacy step validation strictly with canonical `can_manage_subsystem_dept`
            # (removes legacy Club Project Dept Head override over isolated technical teams).
            if not is_mgr:
                raise PermissionDenied(_("Only a leader of the subsystem's unit can validate this step."))
        else:
            allowed = (
                is_mgr
                or access.can_edit_subsystem(subsystem)
                or subsystem.pk in access.subsystem_ids
            )
            if not allowed:
                raise PermissionDenied(_("You cannot update the steps of this subsystem."))

        data = StepUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        done = data.validated_data["is_complete"]

        if row is not None:
            waiting_row = waiting_for_progress_row(row, existing_rows)
            if done and waiting_row is not None:
                message = _("This step waits for the validation step “%(step)s”.") % {
                    "step": waiting_row.lifecycle_step.display_name
                }
                raise ValidationError({"is_complete": message})
            # Also honor earlier global validation steps if a legacy caller created partial rows directly.
            if done and step in applicable:
                waiting_step = waiting_for(step, applicable, existing_by_step)
                if waiting_step is not None and waiting_step.id not in existing_by_step:
                    message = _("This step waits for the validation step “%(step)s”.") % {
                        "step": waiting_step.display_name
                    }
                    raise ValidationError({"is_complete": message})
        else:
            waiting_step = waiting_for(step, applicable, existing_by_step)
            if done and waiting_step is not None:
                message = _("This step waits for the validation step “%(step)s”.") % {
                    "step": waiting_step.display_name
                }
                raise ValidationError({"is_complete": message})
            # If the subsystem had zero rows, seed all applicable steps so future reads keep the full set;
            # if partial rows were pre-created directly in a legacy test, attach just the requested step cleanly.
            if not existing_rows:
                SubsystemStepProgress.objects.bulk_create(
                    [
                        SubsystemStepProgress(
                            subsystem=subsystem,
                            lifecycle_step=s,
                            step_order=idx,
                        )
                        for idx, s in enumerate(applicable, start=1)
                    ],
                    ignore_conflicts=True,
                )
            row, _created = SubsystemStepProgress.objects.get_or_create(
                subsystem=subsystem,
                lifecycle_step=step,
                defaults={"step_order": step.step_order},
            )

        just_done = done and not row.is_complete
        if done != row.is_complete:
            row.is_complete = done
            row.completed_at = timezone.now() if done else None
            row.validated_by = request.user if done and is_val else None
        if "notes" in data.validated_data:
            row.notes = data.validated_data["notes"]
        row.save()

        if just_done:
            SubsystemService.auto_activate_if_planned(
                [subsystem.id],
                actor=request.user,
                source=SubsystemStatusSource.LIFECYCLE_STEP,
                reason=f"Lifecycle step '{step.name}' completed",
            )
            has_val_row = any(r.effective_is_validation_step for r in existing_rows) or row.effective_is_validation_step
            if has_val_row:
                LifecycleService._notify_step_completed(subsystem, row, request.user)
            else:
                notify.step_ticked(
                    subsystem, step, applicable, {**existing_by_step, step.pk: row}, request.user
                )

        refreshed = _base_subsystem_queryset().get(pk=subsystem.pk)
        ctx = _build_detail_context(refreshed, request, lifecycle_steps=all_global)
        return Response(SubsystemDetailSerializer(refreshed, context=ctx).data)


# ------------------------------------------------------------------
# 4. Explicit Status Change & Status History Audit Trail
# ------------------------------------------------------------------


class SubsystemStatusChangeView(APIView):
    """POST /api/subsystems/{id}/status/ — explicit status transition with reason & history."""

    permission_classes = [IsAuthenticated, IsSubsystemStatusEditor]

    @extend_schema(
        summary="Change subsystem status with optional reason (records immutable status history)",
        request=SubsystemStatusChangeSerializer,
        responses=SubsystemStatusChangeResponseSerializer,
    )
    def post(self, request, pk):
        sub = get_object_or_404(Subsystem.objects.select_related("project", "org_unit"), pk=pk)
        self.check_object_permissions(request, sub)
        inp = SubsystemStatusChangeSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        try:
            SubsystemService.change_status(
                actor=request.user,
                subsystem_id=sub.pk,
                new_status=inp.validated_data["status"],
                reason=inp.validated_data.get("reason", ""),
                allow_noop=False,
            )
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)

        refreshed = _base_subsystem_queryset().get(pk=sub.pk)
        latest_hist = (
            SubsystemStatusHistory.objects.filter(subsystem=refreshed)
            .select_related("changed_by")
            .order_by("-changed_at", "-id")
            .first()
        )
        ctx = _build_detail_context(refreshed, request)
        return Response(
            {
                "subsystem": SubsystemDetailSerializer(refreshed, context=ctx).data,
                "history_entry": (
                    SubsystemStatusHistorySerializer(latest_hist).data if latest_hist else None
                ),
            },
            status=status.HTTP_200_OK,
        )


class SubsystemStatusHistoryView(generics.ListAPIView):
    """GET /api/subsystems/{id}/status-history/ — immutable status transition audit log."""

    permission_classes = [IsAuthenticated]
    serializer_class = SubsystemStatusHistorySerializer
    pagination_class = None

    @extend_schema(summary="Immutable status transition audit trail for a subsystem")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        sub = get_object_or_404(Subsystem, pk=self.kwargs["pk"])
        return (
            SubsystemStatusHistory.objects.filter(subsystem=sub)
            .select_related("changed_by")
            .order_by("-changed_at", "-id")
        )


# ------------------------------------------------------------------
# 5. Per-Subsystem Lifecycle Configuration, Custom Steps & Strict Toggle
# ------------------------------------------------------------------


class SubsystemStepsConfigView(APIView):
    """
    GET /api/subsystems/{id}/steps/ — ordered step progress + available project/global catalog steps.
    PUT /api/subsystems/{id}/steps/ — declaratively replace/reorder/override subsystem lifecycle steps.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get a subsystem's configured lifecycle steps and available template/project steps",
        responses=SubsystemStepsConfigResponseSerializer,
    )
    def get(self, request, pk):
        sub = get_object_or_404(Subsystem.objects.select_related("project", "org_unit"), pk=pk)
        rows = LifecycleService.applicable_steps_for_subsystem(sub)
        available = LifecycleService.available_steps_for_project(sub.project)
        return Response(
            {
                "subsystem_id": sub.id,
                "project_id": sub.project_id,
                "can_configure": LifecycleService.can_configure_subsystem_lifecycle(request.user, sub),
                "step_progress": [serialize_progress_row(r) for r in rows],
                "available_steps": LifecycleStepSerializer(available, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Configure/reorder a subsystem's lifecycle steps (preserves completion on kept steps)",
        request=SubsystemLifecycleStepsSetSerializer,
        responses=SubsystemStepsConfigResponseSerializer,
    )
    def put(self, request, pk):
        sub = get_object_or_404(Subsystem.objects.select_related("project", "org_unit"), pk=pk)
        inp = SubsystemLifecycleStepsSetSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        v = inp.validated_data
        try:
            rows = LifecycleService.set_subsystem_steps(
                actor=request.user,
                subsystem=sub,
                steps_spec=v.get("steps"),
                use_default=v.get("use_default", False),
                custom_steps=v.get("custom_steps"),
            )
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        available = LifecycleService.available_steps_for_project(sub.project)
        return Response(
            {
                "subsystem_id": sub.id,
                "project_id": sub.project_id,
                "can_configure": True,
                "step_progress": [serialize_progress_row(r) for r in rows],
                "available_steps": LifecycleStepSerializer(available, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class SubsystemCustomStepCreateView(APIView):
    """POST /api/subsystems/{id}/steps/custom/ — create project-private custom step & attach."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Create a project-scoped custom lifecycle step and attach it to this subsystem",
        request=SubsystemCustomLifecycleStepCreateSerializer,
        responses={201: SubsystemCustomStepCreatedSerializer},
    )
    def post(self, request, pk):
        sub = get_object_or_404(Subsystem.objects.select_related("project", "org_unit"), pk=pk)
        inp = SubsystemCustomLifecycleStepCreateSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        try:
            step, row = LifecycleService.create_subsystem_custom_step(
                actor=request.user,
                subsystem=sub,
                data=inp.validated_data,
            )
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        row = SubsystemStepProgress.objects.select_related("lifecycle_step", "validated_by").get(pk=row.pk)
        return Response(
            {
                "step": LifecycleStepSerializer(step).data,
                "progress": serialize_progress_row(row),
            },
            status=status.HTTP_201_CREATED,
        )


class SubsystemStepToggleView(APIView):
    """POST /api/subsystems/{id}/steps/{step_id}/toggle/ — strict sequential step toggle."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Toggle a subsystem lifecycle step (enforces strict sequential 1->N progression & rollback)",
        request=SubsystemStepToggleSerializer,
        responses=SubsystemStepToggleResponseSerializer,
    )
    def post(self, request, pk, step_id):
        sub = get_object_or_404(Subsystem.objects.select_related("project", "org_unit"), pk=pk)
        step = get_object_or_404(LifecycleStep, pk=step_id)
        inp = SubsystemStepToggleSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        v = inp.validated_data

        if "is_complete" in v:
            target_complete = v["is_complete"]
        else:
            existing = SubsystemStepProgress.objects.filter(
                subsystem=sub, lifecycle_step=step
            ).first()
            target_complete = not bool(existing and existing.is_complete)

        notes = v["notes"] or "" if "notes" in v else None

        try:
            row = LifecycleService.toggle_step_progress(
                actor=request.user,
                subsystem_id=sub.id,
                lifecycle_step_id=step.id,
                is_complete=target_complete,
                notes=notes,
            )
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)

        row = SubsystemStepProgress.objects.select_related(
            "lifecycle_step", "validated_by", "subsystem"
        ).get(pk=row.pk)
        payload = {
            **serialize_progress_row(row),
            "subsystem_status": row.subsystem.status,
        }
        return Response(payload, status=status.HTTP_200_OK)


# ------------------------------------------------------------------
# 6. MemberSubsystem Assignments, Atomic Transitions & Member History
# ------------------------------------------------------------------


class SubsystemMembersView(generics.ListCreateAPIView):
    """
    GET  /api/subsystems/{id}/members/ — list assignments (default active; ?include_inactive=true).
    POST /api/subsystems/{id}/members/ — assign engineer (IsSubsystemManager).
    """

    serializer_class = MemberSubsystemSerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsSubsystemManager()]
        return [IsAuthenticated()]

    @extend_schema(
        summary="List engineer assignments on a subsystem",
        parameters=[
            OpenApiParameter("include_inactive", bool, description="Include ended historical assignments."),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Assign an engineer to this subsystem (must belong to the subsystem's department)",
        request=MemberSubsystemAssignSerializer,
        responses={201: MemberSubsystemSerializer},
    )
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)

    def get_queryset(self):
        sub = get_object_or_404(Subsystem, pk=self.kwargs["pk"])
        qs = MemberSubsystem.objects.filter(subsystem=sub).select_related("member", "subsystem")
        if _parse_bool(self.request.query_params.get("include_inactive")) is not True:
            qs = qs.filter(end_date__isnull=True)
        return qs.order_by("end_date", "member__last_name", "member__first_name", "id")

    def create(self, request, *args, **kwargs):
        sub = get_object_or_404(Subsystem.objects.select_related("org_unit"), pk=self.kwargs["pk"])
        self.check_object_permissions(request, sub)
        inp = MemberSubsystemAssignSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        v = inp.validated_data
        try:
            ms = MemberSubsystemService.assign(
                actor=request.user,
                subsystem_id=sub.id,
                member_id=v["member_id"],
                member_level=v["member_level"],
                start_date=v.get("start_date"),
                note=v.get("note", ""),
            )
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        ms = MemberSubsystem.objects.select_related("member", "subsystem").get(pk=ms.pk)
        return Response(MemberSubsystemSerializer(ms).data, status=status.HTTP_201_CREATED)


class MemberSubsystemDetailView(APIView):
    """
    GET    /api/subsystems/assignments/{id}/ — retrieve assignment.
    PATCH  /api/subsystems/assignments/{id}/ — edit level, start_date, or note (IsSubsystemManager).
    DELETE /api/subsystems/assignments/{id}/ — soft-end assignment preserving history (IsSubsystemManager).
    """

    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsAuthenticated(), IsSubsystemManager()]
        return [IsAuthenticated()]

    def _get_assignment(self, pk: int) -> MemberSubsystem:
        return get_object_or_404(
            MemberSubsystem.objects.select_related("subsystem__org_unit", "member"),
            pk=pk,
        )

    @extend_schema(summary="Retrieve a subsystem assignment", responses=MemberSubsystemSerializer)
    def get(self, request, pk):
        ms = self._get_assignment(pk)
        return Response(MemberSubsystemSerializer(ms).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update a subsystem assignment's level, start date, or note",
        request=MemberSubsystemUpdateSerializer,
        responses=MemberSubsystemSerializer,
    )
    def patch(self, request, pk):
        ms = self._get_assignment(pk)
        self.check_object_permissions(request, ms)
        inp = MemberSubsystemUpdateSerializer(data=request.data, partial=True)
        inp.is_valid(raise_exception=True)
        try:
            ms = MemberSubsystemService.update_assignment(request.user, ms.pk, inp.validated_data)
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        ms = self._get_assignment(ms.pk)
        return Response(MemberSubsystemSerializer(ms).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Soft-end a subsystem assignment (sets end_date; never deletes history)",
        request=MemberSubsystemUnassignSerializer,
        responses={204: None},
    )
    def delete(self, request, pk):
        ms = self._get_assignment(pk)
        self.check_object_permissions(request, ms)
        end_date = None
        note = ""
        if request.data:
            inp = MemberSubsystemUnassignSerializer(data=request.data)
            inp.is_valid(raise_exception=True)
            end_date = inp.validated_data.get("end_date")
            note = inp.validated_data.get("note", "")
        try:
            MemberSubsystemService.unassign(
                actor=request.user,
                assignment_id=ms.pk,
                end_date=end_date,
                note=note,
            )
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberSubsystemTransitionView(APIView):
    """POST /api/subsystems/assignments/{id}/transition/ — atomically transition engineer to another subsystem."""

    permission_classes = [IsAuthenticated, IsSubsystemManager]

    @extend_schema(
        summary="Atomically transition an engineer from one subsystem to another (preserves history)",
        request=MemberSubsystemTransitionSerializer,
        responses=MemberSubsystemTransitionResponseSerializer,
    )
    def post(self, request, pk):
        ms = get_object_or_404(
            MemberSubsystem.objects.select_related("subsystem__org_unit", "member"),
            pk=pk,
        )
        self.check_object_permissions(request, ms)
        inp = MemberSubsystemTransitionSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        v = inp.validated_data
        try:
            old_ms, new_ms = MemberSubsystemService.transition(
                actor=request.user,
                assignment_id=ms.pk,
                to_subsystem_id=v["to_subsystem_id"],
                member_level=v.get("member_level"),
                transition_date=v.get("transition_date"),
                note=v.get("note", ""),
            )
        except (DjangoValidationError, DjangoPermissionDenied) as exc:
            _raise_drf_error(exc)
        old_ms = MemberSubsystem.objects.select_related("member", "subsystem").get(pk=old_ms.pk)
        new_ms = MemberSubsystem.objects.select_related("member", "subsystem").get(pk=new_ms.pk)
        return Response(
            {
                "ended_assignment": MemberSubsystemSerializer(old_ms).data,
                "new_assignment": MemberSubsystemSerializer(new_ms).data,
            },
            status=status.HTTP_200_OK,
        )


class MemberSubsystemHistoryView(APIView):
    """GET /api/subsystems/members/{member_id}/history/ — active + historical subsystem timeline (PII-safe)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Complete active and historical subsystem timeline for a member",
        parameters=[
            OpenApiParameter("is_active", bool, description="Filter to active (true) or ended (false) assignments."),
            OpenApiParameter("org_unit", int, description="Filter by technical department ID."),
            OpenApiParameter("project", int, description="Filter by project ID."),
            OpenApiParameter("exclude_complete", bool, description="Exclude assignments whose subsystem is complete."),
        ],
        responses=MemberSubsystemHistoryResponseSerializer,
    )
    def get(self, request, member_id):
        member = get_object_or_404(Member, pk=member_id)
        entries = MemberSubsystemService.get_member_history(member.id)

        active_count = sum(1 for e in entries if e["is_active"])
        active_incomplete_count = sum(
            1
            for e in entries
            if e["is_active"] and e["current_subsystem_status"] != SubsystemStatus.COMPLETE
        )

        params = request.query_params
        is_active_filter = _parse_bool(params.get("is_active"))
        if is_active_filter is not None:
            entries = [e for e in entries if e["is_active"] is is_active_filter]

        raw_org = (params.get("org_unit") or "").strip()
        if raw_org:
            org_id = _parse_int(raw_org, "org_unit")
            entries = [e for e in entries if e["org_unit_id"] == org_id]

        raw_proj = (params.get("project") or "").strip()
        if raw_proj:
            proj_id = _parse_int(raw_proj, "project")
            entries = [e for e in entries if e["project_id"] == proj_id]

        if _parse_bool(params.get("exclude_complete")) is True:
            entries = [
                e for e in entries if e["current_subsystem_status"] != SubsystemStatus.COMPLETE
            ]

        return Response(
            {
                "member_id": member.id,
                "member_full_name": member_display_name(member),
                "active_count": active_count,
                "active_incomplete_count": active_incomplete_count,
                "history": MemberSubsystemHistoryEntrySerializer(entries, many=True).data,
            },
            status=status.HTTP_200_OK,
        )
