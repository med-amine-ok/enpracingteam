from django.db.models import Case, IntegerField, Prefetch, Q, Value, When
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view, inline_serializer
from rest_framework import generics, mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.members.access import is_club_system_admin
from apps.subsystems.models import Subsystem
from apps.tasks.models import UNRESOLVED, Task, TaskStatus

from .access import work_access_for
from .health import overdue_count, project_scope_q, scoped_count_subquery
from .models import (
    Project,
    ProjectHierarchyRole,
    ProjectMember,
    ProjectMemberScope,
    ProjectStatus,
    ProjectType,
)
from .permissions import IsProjectAdminOrManager, ProjectPermission
from .serializers import (
    ProjectDeleteBlockedSerializer,
    ProjectDetailSerializer,
    ProjectMemberUpdateSerializer,
    ProjectMemberWriteSerializer,
    ProjectSerializer,
    ProjectTeamMemberSerializer,
)
from .services import ProjectDeleteBlockedError, ProjectMemberService, ProjectService

# Active projects first, then the coming ones, then the paused and finished ones.
STATUS_ORDER = Case(
    When(status=ProjectStatus.ACTIVE, then=Value(0)),
    When(status=ProjectStatus.PLANNED, then=Value(1)),
    When(status=ProjectStatus.ON_HOLD, then=Value(2)),
    default=Value(3),
    output_field=IntegerField(),
)

VALID_ORDERINGS = {
    "name": "name",
    "-name": "-name",
    "start_date": "start_date",
    "-start_date": "-start_date",
    "progress": "progress",
    "-progress": "-progress",
    "status": "status",
}


def annotated_project_queryset():
    scope = project_scope_q()
    return (
        Project.objects.select_related(
            "org_unit",
            "project_manager",
            "parent_project",
            "related_technical_project",
            "season",
        )
        .prefetch_related(
            "departments",
            "department_participations__org_unit",
            "sub_projects__departments",
            "sub_projects__department_participations__org_unit",
            "related_club_projects",
        )
        .annotate(
            tasks_total=scoped_count_subquery(Task.objects.filter(scope)),
            tasks_done=scoped_count_subquery(
                Task.objects.filter(scope, status=TaskStatus.VALIDATED)
            ),
            # A task with a blocker not resolved yet (apps/tasks: decision D-012).
            tasks_blocked=scoped_count_subquery(
                Task.objects.filter(scope, blockers__status__in=UNRESOLVED)
            ),
            subsystems_count=scoped_count_subquery(Subsystem.objects.filter(scope)),
            member_count=scoped_count_subquery(
                ProjectMember.objects.filter(
                    scope, is_active=True, end_date__isnull=True
                ),
                field="member_id",
            ),
            tasks_overdue=overdue_count(timezone.localdate()),
            status_order=STATUS_ORDER,
        )
    )


@extend_schema_view(
    list=extend_schema(
        summary="Projects (every member sees all of them)",
        parameters=[
            OpenApiParameter("status", enum=ProjectStatus.values, description="Only this status."),
            OpenApiParameter(
                "project_type",
                enum=ProjectType.values,
                description="Only this project type ('club' for club departments, 'technical' for all other units).",
            ),
            OpenApiParameter(
                "hierarchy_role",
                enum=ProjectHierarchyRole.values,
                description="Only this hierarchy role ('program' for technical programs, 'part' for child parts).",
            ),
            OpenApiParameter("season", int, description="Only projects belonging to this season ID."),
            OpenApiParameter(
                "parent_project",
                str,
                description="Filter by parent Program ID, code, or 'none'/'null' for top-level projects.",
            ),
            OpenApiParameter(
                "related_technical_project",
                str,
                description="Filter Club projects linked to this Technical project ID, code, or 'none'/'null'.",
            ),
            OpenApiParameter("search", str, description="Search in project name, code, key, or description."),
            OpenApiParameter(
                "ordering",
                enum=list(VALID_ORDERINGS.keys()),
                description="Sort order (defaults to active-first then name).",
            ),
            OpenApiParameter("mine", bool, description="Only the projects I work on, manage or lead."),
        ],
    ),
    retrieve=extend_schema(summary="A project, with its hierarchy and current team"),
    create=extend_schema(summary="Create a project (club admins and unit leaders)"),
    partial_update=extend_schema(
        summary="Change a project (admins and its manager; unit and manager: admins only)"
    ),
    destroy=extend_schema(
        summary="Safely delete a project (Club System Admins only; returns blocking relations if linked)",
        responses={204: None, 400: ProjectDeleteBlockedSerializer},
    ),
)
class ProjectViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    permission_classes = [IsAuthenticated, ProjectPermission]

    def get_serializer_class(self):
        return ProjectDetailSerializer if self.action == "retrieve" else ProjectSerializer

    def get_queryset(self):
        projects = annotated_project_queryset()
        if self.action == "retrieve":
            projects = projects.prefetch_related(
                Prefetch(
                    "members",
                    queryset=ProjectMember.objects.filter(is_active=True, end_date__isnull=True)
                    .select_related(
                        "project",
                        "member",
                        "role_ref",
                        "role_ref__permission_group",
                        "org_unit",
                        "subsystem",
                        "assigned_by",
                    )
                    .order_by("-is_project_manager", "member__last_name", "member__first_name"),
                    to_attr="current_team",
                )
            )
        params = self.request.query_params
        if params.get("status"):
            projects = projects.filter(status=params["status"])
        if params.get("project_type"):
            projects = projects.filter(project_type=params["project_type"])
        hierarchy_param = (params.get("hierarchy_role") or "").strip()
        if hierarchy_param:
            if hierarchy_param.lower() in ("none", "null"):
                projects = projects.filter(hierarchy_role__isnull=True)
            else:
                projects = projects.filter(hierarchy_role=hierarchy_param)
        # Backward-compatible translation for legacy ?project_kind= and ?category= filters.
        legacy_kind = (params.get("project_kind") or "").strip()
        if legacy_kind:
            if legacy_kind == "club":
                projects = projects.filter(project_type=ProjectType.CLUB)
            elif legacy_kind == "technical_program":
                projects = projects.filter(
                    project_type=ProjectType.TECHNICAL, hierarchy_role=ProjectHierarchyRole.PROGRAM
                )
            elif legacy_kind == "technical_part":
                projects = projects.filter(
                    project_type=ProjectType.TECHNICAL, hierarchy_role=ProjectHierarchyRole.PART
                )
            elif legacy_kind == "technical_standalone":
                projects = projects.filter(
                    project_type=ProjectType.TECHNICAL,
                    hierarchy_role=ProjectHierarchyRole.PROGRAM,
                    sub_projects__isnull=True,
                )
            else:
                projects = projects.none()
        legacy_cat = (params.get("category") or "").strip()
        if legacy_cat:
            if legacy_cat == "club_project":
                projects = projects.filter(project_type=ProjectType.CLUB)
            elif legacy_cat == "formula_student":
                projects = projects.filter(
                    project_type=ProjectType.TECHNICAL, hierarchy_role=ProjectHierarchyRole.PROGRAM
                )
            elif legacy_cat in ("ic", "ev", "complementary_competition"):
                projects = projects.filter(project_type=ProjectType.TECHNICAL).exclude(
                    hierarchy_role=ProjectHierarchyRole.PROGRAM
                )
            else:
                projects = projects.none()
        if params.get("season") and params["season"].isdigit():
            projects = projects.filter(season_id=int(params["season"]))
        parent_param = (params.get("parent_project") or "").strip()
        if parent_param:
            if parent_param.lower() in ("none", "null"):
                projects = projects.filter(parent_project__isnull=True)
            elif parent_param.isdigit():
                projects = projects.filter(parent_project_id=int(parent_param))
            else:
                projects = projects.filter(parent_project__code=parent_param)
        related_param = (params.get("related_technical_project") or "").strip()
        if related_param:
            if related_param.lower() in ("none", "null"):
                projects = projects.filter(related_technical_project__isnull=True)
            elif related_param.isdigit():
                projects = projects.filter(related_technical_project_id=int(related_param))
            else:
                projects = projects.filter(related_technical_project__code=related_param)
        search = (params.get("search") or "").strip()
        if search:
            projects = projects.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(code__icontains=search)
                | Q(key__icontains=search)
            )
        if params.get("mine") in ("1", "true"):
            access = work_access_for(self.request)
            projects = projects.filter(
                Q(pk__in=access.project_ids) | Q(org_unit_id__in=access.led_unit_ids)
            )
        ordering = params.get("ordering")
        if ordering in VALID_ORDERINGS:
            projects = projects.order_by(VALID_ORDERINGS[ordering])
        else:
            projects = projects.order_by("status_order", "name")
        return projects

    @extend_schema(
        summary="Whether the viewer creates projects, and for which units (club admins: any; leaders: theirs)",
        responses=inline_serializer(
            "ProjectCreating",
            {
                "can_create": serializers.BooleanField(),
                "unit_ids": serializers.ListField(
                    child=serializers.IntegerField(), help_text="The units the viewer may create a project for."
                ),
                "can_name_manager": serializers.BooleanField(help_text="May name the project manager (club admins)."),
                "can_use_wizard": serializers.BooleanField(
                    help_text="May launch the resumable multi-step Project Creation Wizard (club system admins)."
                ),
            },
        ),
    )
    @action(detail=False, methods=["get"])
    def creating(self, request):
        access = work_access_for(request)
        can_create = access.can_create_project()
        return Response(
            {
                "can_create": can_create,
                "unit_ids": sorted(access.project_unit_ids()) if can_create else [],
                "can_name_manager": access.is_admin or bool(access.ctx.team_admin_root_ids),
                "can_use_wizard": is_club_system_admin(request.user),
            }
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = serializer.save()
        # Answer with the project as listed (its counts come from the annotated queryset).
        return Response(self.get_serializer(self.get_queryset().get(pk=project.pk)).data, status=201)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            ProjectService.delete(request.user, instance)
        except ProjectDeleteBlockedError as exc:
            return Response(
                {
                    "detail": exc.message,
                    "blocking_relations": exc.blocking_relations,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


def _base_project_member_queryset(project_id: int, *, include_child_parts: bool = False):
    scope = (
        Q(project_id=project_id) | Q(project__parent_project_id=project_id)
        if include_child_parts
        else Q(project_id=project_id)
    )
    qs = (
        ProjectMember.objects.filter(scope)
        .select_related(
            "project",
            "member",
            "role_ref",
            "role_ref__permission_group",
            "org_unit",
            "subsystem",
            "assigned_by",
        )
    )
    if include_child_parts:
        qs = qs.annotate(
            _is_direct=Case(
                When(project_id=project_id, then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            )
        ).order_by(
            "_is_direct",
            "project__name",
            "-is_project_manager",
            "-is_active",
            "member__last_name",
            "member__first_name",
            "id",
        )
    else:
        qs = qs.order_by(
            "-is_project_manager",
            "-is_active",
            "member__last_name",
            "member__first_name",
            "id",
        )
    return qs


class ProjectMemberListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/projects/<pk>/members/ — List scoped project roster (rolls up child Parts for Programs unless ?direct_only=true).
    POST /api/projects/<pk>/members/ — Add a scoped member (or swap PM atomically).
    """

    serializer_class = ProjectTeamMemberSerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsProjectAdminOrManager()]
        return [IsAuthenticated()]

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        pk = self.kwargs.get("pk")
        if pk is not None:
            ctx["parent_project_id"] = int(pk)
        return ctx

    def get_queryset(self):
        project = get_object_or_404(Project, pk=self.kwargs["pk"])
        direct_only = (self.request.query_params.get("direct_only") or "").strip().lower() in (
            "true",
            "1",
            "yes",
        )
        include_children = project.is_program and not direct_only
        qs = _base_project_member_queryset(project.id, include_child_parts=include_children)

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(is_active=False)

        scope_type = (self.request.query_params.get("scope_type") or "").strip()
        if scope_type:
            qs = qs.filter(scope_type=scope_type)

        is_pm = self.request.query_params.get("is_project_manager")
        if is_pm is not None:
            if is_pm.lower() in ("true", "1"):
                qs = qs.filter(is_project_manager=True)
            elif is_pm.lower() in ("false", "0"):
                qs = qs.filter(is_project_manager=False)

        return qs

    @extend_schema(
        summary="List project team assignments (rolls up child Parts for Programs unless direct_only=true)",
        parameters=[
            OpenApiParameter("is_active", bool, description="Filter by active/historical assignments."),
            OpenApiParameter("scope_type", enum=ProjectMemberScope.values, description="Filter by assignment scope."),
            OpenApiParameter("is_project_manager", bool, description="Filter by Project Manager flag."),
            OpenApiParameter("direct_only", bool, description="Return only direct assignments on this project (disable Program rollup)."),
        ],
        responses={200: ProjectTeamMemberSerializer(many=True)},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Add a scoped member to a project (or swap Project Manager atomically)",
        request=ProjectMemberWriteSerializer,
        responses={201: ProjectTeamMemberSerializer},
    )
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        project = get_object_or_404(
            Project.objects.select_related("org_unit", "parent_project"), pk=self.kwargs["pk"]
        )
        inp = ProjectMemberWriteSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        pm_row = ProjectMemberService.add_member(request.user, project, inp.validated_data)
        hydrated = _base_project_member_queryset(project.id).get(pk=pm_row.pk)
        return Response(
            ProjectTeamMemberSerializer(
                hydrated, context={**self.get_serializer_context(), "parent_project_id": project.id}
            ).data,
            status=status.HTTP_201_CREATED,
        )


class ProjectMemberDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET    /api/projects/<pk>/members/<pm_id>/ — Retrieve one project member assignment.
    PATCH  /api/projects/<pk>/members/<pm_id>/ — Update role, scope, org_unit, or PM flag.
    DELETE /api/projects/<pk>/members/<pm_id>/ — Soft-end project member assignment.
    """

    serializer_class = ProjectTeamMemberSerializer
    http_method_names = ["get", "patch", "delete", "head", "options"]
    lookup_url_kwarg = "pm_id"

    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsAuthenticated(), IsProjectAdminOrManager()]
        return [IsAuthenticated()]

    def get_queryset(self):
        return _base_project_member_queryset(self.kwargs["pk"])

    @extend_schema(
        summary="Retrieve a project member assignment",
        responses={200: ProjectTeamMemberSerializer},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Update a project member assignment (or promote/swap Project Manager)",
        request=ProjectMemberUpdateSerializer,
        responses={200: ProjectTeamMemberSerializer},
    )
    def patch(self, request, *args, **kwargs):
        instance = self.get_object()
        inp = ProjectMemberUpdateSerializer(data=request.data, partial=True)
        inp.is_valid(raise_exception=True)
        pm_row = ProjectMemberService.update_member(request.user, instance, inp.validated_data)
        hydrated = _base_project_member_queryset(instance.project_id).get(pk=pm_row.pk)
        return Response(ProjectTeamMemberSerializer(hydrated).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Soft-end a project member assignment",
        responses={204: None},
    )
    def delete(self, request, *args, **kwargs):
        instance = self.get_object()
        ProjectMemberService.remove_member(request.user, instance)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectSubsystemsView(APIView):
    """
    GET /api/projects/<pk>/subsystems/ — list subsystems for a project (automatically includes
    child Parts when `hierarchy_role == 'program'`). Supports `?view=tree` and `?org_unit=<id>`.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="List or tree-view subsystems of a project (rolls up child Parts for Programs)",
        parameters=[
            OpenApiParameter("view", enum=["flat", "tree"], description="Return flat list or nested hierarchy tree."),
            OpenApiParameter("org_unit", int, description="Filter by technical department ID."),
        ],
        responses={
            200: inline_serializer(
                name="ProjectSubsystemsResponse",
                fields={
                    "project_id": serializers.IntegerField(),
                    "project_type": serializers.ChoiceField(choices=ProjectType.choices),
                    "hierarchy_role": serializers.ChoiceField(
                        choices=ProjectHierarchyRole.choices, allow_null=True
                    ),
                    "view": serializers.CharField(),
                    "subsystems": serializers.ListField(child=serializers.DictField()),
                },
            )
        },
    )
    def get(self, request, pk):
        from apps.subsystems.models import LifecycleStep
        from apps.subsystems.serializers import SubsystemSerializer
        from apps.subsystems.services import SubsystemService
        from apps.subsystems.views import _base_subsystem_queryset

        project = get_object_or_404(Project, pk=pk)
        project_ids = [project.id]
        if project.hierarchy_role == ProjectHierarchyRole.PROGRAM:
            child_ids = list(Project.objects.filter(parent_project=project).values_list("id", flat=True))
            project_ids.extend(child_ids)

        raw_ou = (request.query_params.get("org_unit") or "").strip()
        org_unit_id = None
        if raw_ou:
            if not raw_ou.isdigit():
                raise DRFValidationError({"org_unit": "A number is expected."})
            org_unit_id = int(raw_ou)

        view_mode = (request.query_params.get("view") or "flat").strip().lower()
        if view_mode == "tree":
            tree = SubsystemService.build_tree(project_ids=project_ids, org_unit_id=org_unit_id)
            return Response(
                {
                    "project_id": project.id,
                    "project_type": project.project_type,
                    "hierarchy_role": project.hierarchy_role,
                    "view": "tree",
                    "subsystems": tree,
                },
                status=status.HTTP_200_OK,
            )

        qs = _base_subsystem_queryset().filter(project_id__in=project_ids).order_by(
            "project__name", "parent_subsystem_id", "name"
        )
        if org_unit_id is not None:
            qs = qs.filter(org_unit_id=org_unit_id)
        subs = list(qs)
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
        return Response(
            {
                "project_id": project.id,
                "project_type": project.project_type,
                "hierarchy_role": project.hierarchy_role,
                "view": "flat",
                "subsystems": serializer.data,
            },
            status=status.HTTP_200_OK,
        )
