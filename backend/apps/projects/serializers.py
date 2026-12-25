import re

from django.db import IntegrityError, transaction
from django.db.models import Case, IntegerField, Q, Value, When
from django.utils import timezone
from django.utils.translation import gettext as _
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.members.models import Member, OrgUnit, OrgUnitType, Role
from apps.members.serializers import (
    MemberSummarySerializer,
    OrgUnitSummarySerializer,
    RoleSerializer,
    SubsystemBriefSerializer,
)
from apps.members.services import GroupSyncService
from apps.subsystems.models import Subsystem
from apps.task_management.models import Season
from apps.task_management.services.progress import projects_progress

from .access import work_access_for
from .health import ProjectHealth, project_health
from .models import Project, ProjectHierarchyRole, ProjectMember, ProjectMemberScope, ProjectType
from .services import (
    PROJECT_DEPARTMENT,
    PROJECT_MANAGER_ROLE,
    ProjectMemberService,
    ProjectService,
    give_manager_role,
)
from .services.project_service import LAUNCHED_STATUSES

__all__ = [
    "PROJECT_DEPARTMENT",
    "PROJECT_MANAGER_ROLE",
    "ProjectDeleteBlockedSerializer",
    "ProjectDetailSerializer",
    "ProjectMemberUpdateSerializer",
    "ProjectMemberWriteSerializer",
    "ProjectPermissionsSerializer",
    "ProjectRelationSummarySerializer",
    "ProjectSerializer",
    "ProjectSummarySerializer",
    "ProjectTeamMemberSerializer",
    "give_manager_role",
]


class ProjectSummarySerializer(serializers.ModelSerializer):
    """A project inside other objects (the project of a subsystem or of a task)."""

    class Meta:
        model = Project
        fields = ["id", "name", "project_type", "hierarchy_role"]


class ProjectRelationSummarySerializer(serializers.ModelSerializer):
    """Lightweight non-recursive summary for parent_project (Program) and sub_projects (Parts)."""

    class Meta:
        model = Project
        fields = ["id", "code", "key", "name", "project_type", "hierarchy_role", "status", "progress"]
        read_only_fields = fields


class ProjectPermissionsSerializer(serializers.Serializer):
    edit = serializers.BooleanField(help_text="May change name, description, status and dates.")
    create_task = serializers.BooleanField(help_text="May create tasks in this project.")
    estimate_tasks = serializers.BooleanField(
        help_text="Sets the points and dates of its tasks outside a subsystem (see the subsystem's permissions)."
    )
    clone_blueprint = serializers.BooleanField(
        help_text="May clone another technical project's subsystem blueprint into this project."
    )
    can_designate_pm = serializers.BooleanField(
        help_text="May designate, swap, or demote this project's Project Manager."
    )


class ProjectDeleteBlockedSerializer(serializers.Serializer):
    detail = serializers.CharField()
    blocking_relations = serializers.DictField(child=serializers.IntegerField())


class ProjectSerializer(serializers.ModelSerializer):
    code = serializers.SlugField(max_length=100, required=False, allow_null=True, allow_blank=True)
    project_type = serializers.ChoiceField(choices=ProjectType.choices, required=False)
    hierarchy_role = serializers.ChoiceField(
        choices=ProjectHierarchyRole.choices, required=False, allow_null=True
    )
    parent_project = ProjectRelationSummarySerializer(read_only=True, allow_null=True)
    parent_project_id = serializers.PrimaryKeyRelatedField(
        source="parent_project",
        queryset=Project.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    sub_projects = ProjectRelationSummarySerializer(many=True, read_only=True)
    related_technical_project = ProjectRelationSummarySerializer(read_only=True, allow_null=True)
    related_technical_project_id = serializers.PrimaryKeyRelatedField(
        source="related_technical_project",
        queryset=Project.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    org_unit = OrgUnitSummarySerializer(read_only=True)
    org_unit_id = serializers.PrimaryKeyRelatedField(
        source="org_unit", queryset=OrgUnit.objects.filter(is_active=True), write_only=True
    )
    departments = OrgUnitSummarySerializer(many=True, read_only=True)
    effective_departments = serializers.SerializerMethodField()
    department_ids = serializers.PrimaryKeyRelatedField(
        source="departments",
        many=True,
        queryset=OrgUnit.objects.filter(is_active=True),
        write_only=True,
        required=False,
        help_text="The departments taking part (their heads create and lead its tasks).",
    )
    participating_departments = serializers.SerializerMethodField()
    project_manager = MemberSummarySerializer(read_only=True, allow_null=True)
    project_manager_id = serializers.PrimaryKeyRelatedField(
        source="project_manager",
        queryset=Member.objects.filter(is_active=True),
        write_only=True,
        allow_null=True,
        required=False,
    )
    season_id = serializers.PrimaryKeyRelatedField(
        source="season",
        queryset=Season.objects.all(),
        required=False,
        allow_null=True,
    )
    progress = serializers.IntegerField(min_value=0, max_value=100, required=False)
    # Counts annotated by the view's queryset (ProjectViewSet.get_queryset).
    deliverables_total = serializers.IntegerField(
        read_only=True, help_text="Official deliverables of its work orders (a program: its parts' too)."
    )
    deliverables_done = serializers.IntegerField(read_only=True, help_text="Validated.")
    deliverables_blocked = serializers.IntegerField(
        read_only=True, help_text="Open deliverables a blocker holds back, partly or fully."
    )
    deliverables_overdue = serializers.IntegerField(
        read_only=True, help_text="Past their deadline, and not submitted yet."
    )
    work_progress = serializers.SerializerMethodField()
    subsystems_count = serializers.IntegerField(read_only=True)
    member_count = serializers.IntegerField(read_only=True)
    health = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()
    can_manage_team = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id",
            "code",
            "name",
            "key",
            "project_type",
            "hierarchy_role",
            "parent_project",
            "parent_project_id",
            "sub_projects",
            "related_technical_project",
            "related_technical_project_id",
            "status",
            "progress",
            "description",
            "start_date",
            "end_date",
            "season_id",
            "org_unit",
            "org_unit_id",
            "departments",
            "effective_departments",
            "department_ids",
            "participating_departments",
            "project_manager",
            "project_manager_id",
            "deliverables_total",
            "deliverables_done",
            "deliverables_blocked",
            "deliverables_overdue",
            "work_progress",
            "subsystems_count",
            "member_count",
            "health",
            "permissions",
            "can_delete",
            "can_manage_team",
        ]
        extra_kwargs = {
            "key": {"help_text": 'The prefix of its tasks\' references: 2 to 10 capitals and digits ("EV27").'},
        }

    def to_internal_value(self, data):
        """
        Normalize blank hierarchy_role strings to None and keep backward-compatible translation
        for legacy `category` / `project_kind` write keys into canonical `project_type` and `hierarchy_role`.
        """
        if isinstance(data, dict):
            needs_copy = (
                "category" in data
                or "project_kind" in data
                or data.get("hierarchy_role") == ""
            )
            if needs_copy:
                mutable = dict(data)
                if mutable.get("hierarchy_role") == "":
                    mutable["hierarchy_role"] = None
                if "category" in mutable or "project_kind" in mutable:
                    legacy_cat = (
                        (mutable.pop("category", None) or "").strip()
                        if isinstance(data.get("category"), str)
                        else mutable.pop("category", None)
                    )
                    legacy_kind = (
                        (mutable.pop("project_kind", None) or "").strip()
                        if isinstance(data.get("project_kind"), str)
                        else mutable.pop("project_kind", None)
                    )
                    if "project_type" not in mutable:
                        if legacy_kind == "club" or legacy_cat == "club_project":
                            mutable["project_type"] = ProjectType.CLUB
                        elif legacy_kind in (
                            "technical_program",
                            "technical_part",
                            "technical_standalone",
                        ) or legacy_cat in (
                            "formula_student",
                            "ic",
                            "ev",
                            "complementary_competition",
                        ):
                            mutable["project_type"] = ProjectType.TECHNICAL
                    if "hierarchy_role" not in mutable:
                        if legacy_kind == "club" or legacy_cat == "club_project":
                            mutable["hierarchy_role"] = None
                        elif legacy_kind in ("technical_program", "technical_standalone") or legacy_cat == "formula_student":
                            mutable["hierarchy_role"] = ProjectHierarchyRole.PROGRAM
                        elif mutable.get("parent_project_id") is not None or legacy_kind == "technical_part":
                            mutable["hierarchy_role"] = (
                                ProjectHierarchyRole.PART
                                if mutable.get("parent_project_id") is not None
                                else ProjectHierarchyRole.PROGRAM
                            )
                data = mutable
        return super().to_internal_value(data)

    def validate_code(self, value):
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if Project.objects.filter(code=cleaned).exclude(pk=getattr(self.instance, "pk", None)).exists():
            raise serializers.ValidationError(_("Another project already has this code."))
        return cleaned

    def validate_key(self, key):
        key = key.strip().upper()
        if key and not re.fullmatch(r"[A-Z0-9]{2,10}", key):
            raise serializers.ValidationError(_("Give 2 to 10 capital letters or digits, e.g. EV27."))
        if re.fullmatch(r"P\d+", key):  # the references of a project without its key: P12-007
            raise serializers.ValidationError(_("P followed by digits is kept for the projects without a key."))
        if key and Project.objects.filter(key=key).exclude(pk=getattr(self.instance, "pk", None)).exists():
            raise serializers.ValidationError(_("Another project already has this key."))
        project = self.instance
        if (
            project is not None
            and project.key
            and key != project.key
            and project.tasks.exists()
            and not work_access_for(self.context["request"]).is_admin
        ):
            # Its tasks' references are already written in comments, e-mails and reports.
            raise serializers.ValidationError(_("This project's tasks are numbered with its key: an admin changes it."))
        return key

    def save(self, **kwargs):
        request = self.context.get("request")
        actor = getattr(request, "user", None)
        is_create = self.instance is None
        prev_pm_id = getattr(self.instance, "project_manager_id", None) if self.instance is not None else None
        prev_status = getattr(self.instance, "status", None) if self.instance is not None else None
        departments_provided = "departments" in self.validated_data
        departments = self.validated_data.get("departments") if departments_provided else None
        try:
            with transaction.atomic():
                project = super().save(**kwargs)
                if departments_provided and departments is not None:
                    ProjectService.sync_departments(project, departments)
                is_team_program = (
                    project.project_type == ProjectType.TECHNICAL
                    and project.hierarchy_role == ProjectHierarchyRole.PROGRAM
                    and project.org_unit.type == OrgUnitType.TECHNICAL_TEAM
                )
                if is_create and is_team_program:
                    ProjectService.ensure_program_team_board(actor, project)
                elif "project_manager" in self.validated_data:
                    if (
                        is_team_program
                        and project.project_manager_id is not None
                        and ProjectService.find_team_board(project.org_unit) is not None
                    ):
                        ProjectService.ensure_program_team_board(actor, project)
                    else:
                        give_manager_role(project)
                        ProjectMemberService.sync_pm_row_for_project(project, actor=actor)
                affected = {mid for mid in (prev_pm_id, project.project_manager_id) if mid is not None}
                if affected and (prev_pm_id != project.project_manager_id or prev_status != project.status):
                    GroupSyncService.sync_members(affected, sync_staff=True)
                return project
        except IntegrityError as clash:  # another project took the key/code between the check and the save
            raise serializers.ValidationError({"key": [_("Another project already has this key.")]}) from clash

    @extend_schema_field(serializers.ListField(child=serializers.IntegerField()))
    def get_participating_departments(self, project) -> list[int]:
        dept_ids = {p.org_unit_id for p in project.department_participations.all()}
        dept_ids.update(u.id for u in project.departments.all())
        if project.hierarchy_role == ProjectHierarchyRole.PROGRAM:
            for child in project.sub_projects.all():
                dept_ids.update(p.org_unit_id for p in child.department_participations.all())
                dept_ids.update(u.id for u in child.departments.all())
        return sorted(dept_ids)

    @extend_schema_field(OrgUnitSummarySerializer(many=True))
    def get_effective_departments(self, project):
        """Own departments plus, for a Program, all departments of its child Parts."""
        units_by_id: dict[int, OrgUnit] = {}
        for u in project.departments.all():
            units_by_id[u.id] = u
        for p in project.department_participations.all():
            units_by_id.setdefault(p.org_unit_id, p.org_unit)
        if project.hierarchy_role == ProjectHierarchyRole.PROGRAM:
            for child in project.sub_projects.all():
                for u in child.departments.all():
                    units_by_id.setdefault(u.id, u)
                for p in child.department_participations.all():
                    units_by_id.setdefault(p.org_unit_id, p.org_unit)
        ordered = sorted(units_by_id.values(), key=lambda u: (u.name.lower(), u.id))
        return OrgUnitSummarySerializer(ordered, many=True).data

    def progress_of(self, project):
        """Read once for the whole list, then kept for the other projects of the answer."""
        known = self.context.setdefault("projects_progress", {})
        if project.pk not in known:
            many = isinstance(self.parent, serializers.ListSerializer)
            known.update(projects_progress(self.parent.instance if many else [project]))
        return known[project.pk]

    @extend_schema_field(serializers.FloatField(allow_null=True))
    def get_work_progress(self, project):
        """Its official progress in %, as on the Work orders pages; null when nothing is planned yet."""
        value = self.progress_of(project)
        return None if value is None else float(value)

    @extend_schema_field(serializers.ChoiceField(choices=ProjectHealth.choices))
    def get_health(self, project):
        """In preparation, on track, at risk, on hold, completed (apps/projects/health.py)."""
        return project_health(project, timezone.localdate(), self.progress_of(project))

    @extend_schema_field(ProjectPermissionsSerializer)
    def get_permissions(self, project):
        from apps.members.access import is_club_system_admin, is_technical_team_admin
        from apps.projects.permissions import can_designate_project_manager

        request = self.context["request"]
        access = work_access_for(request)
        user = request.user
        can_clone = bool(
            project.project_type == ProjectType.TECHNICAL
            and (
                is_club_system_admin(user)
                or (project.org_unit_id is not None and is_technical_team_admin(user, project.org_unit))
            )
        )
        return {
            "edit": access.can_edit_project(project),
            "create_task": access.can_create_task(project),
            "estimate_tasks": access.validates(project),
            "clone_blueprint": can_clone,
            "can_designate_pm": can_designate_project_manager(user, project),
        }

    def get_can_delete(self, project) -> bool:
        return work_access_for(self.context["request"]).can_delete_project(project)

    def get_can_manage_team(self, project) -> bool:
        return work_access_for(self.context["request"]).can_manage_team(project)

    def validate(self, attrs):
        access = work_access_for(self.context["request"])
        if self.instance is not None and not access.is_admin:
            if "org_unit" in attrs:
                raise PermissionDenied(_("Only club admins can change the owning unit or the project manager."))
            if "project_manager" in attrs and not (
                self.instance.org_unit_id is not None
                and self.instance.org_unit_id in access.ctx.team_admin_unit_ids
            ):
                raise PermissionDenied(_("Only club admins can change the owning unit or the project manager."))
        if self.instance is None and not access.is_admin:
            # A leader creates a project for a unit they lead; System Admins (and Technical Team Board
            # admins within their own technical team) name project managers.
            if attrs.get("org_unit") is not None and attrs["org_unit"].pk not in access.project_unit_ids():
                raise serializers.ValidationError(
                    {"org_unit_id": _("You may only create projects for a unit you lead.")}
                )
            if attrs.get("project_manager") is not None:
                unit = attrs.get("org_unit")
                if unit is None or unit.pk not in access.ctx.team_admin_unit_ids:
                    raise serializers.ValidationError(
                        {"project_manager_id": _("Only club admins name a project manager.")}
                    )

        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": _("The end date cannot be before the start date.")})

        # Validate project_type and Program/Part hierarchy compatibility, auto-inferring defaults when omitted.
        org_unit = attrs.get("org_unit", getattr(self.instance, "org_unit", None))
        parent_project = attrs.get("parent_project", getattr(self.instance, "parent_project", None))

        if "project_type" in attrs:
            project_type = attrs["project_type"]
        elif org_unit is not None and (self.instance is None or "org_unit" in attrs):
            project_type = Project.infer_project_type(org_unit)
            attrs["project_type"] = project_type
        else:
            project_type = getattr(self.instance, "project_type", ProjectType.CLUB)

        if "hierarchy_role" in attrs:
            hierarchy_role = attrs["hierarchy_role"]
        elif self.instance is None:
            hierarchy_role = Project.infer_hierarchy_role(
                project_type=project_type, parent_project=parent_project
            )
            attrs["hierarchy_role"] = hierarchy_role
        elif project_type == ProjectType.CLUB:
            hierarchy_role = None
            attrs["hierarchy_role"] = None
        elif "parent_project" in attrs:
            hierarchy_role = (
                ProjectHierarchyRole.PART
                if parent_project is not None
                else ProjectHierarchyRole.PROGRAM
            )
            attrs["hierarchy_role"] = hierarchy_role
        else:
            hierarchy_role = self.instance.hierarchy_role

        ProjectService.validate_type_and_hierarchy(
            project_type,
            hierarchy_role,
            parent_project,
            org_unit=org_unit,
            instance=self.instance,
        )
        related_tech = attrs.get(
            "related_technical_project",
            getattr(self.instance, "related_technical_project", None),
        )
        ProjectService.validate_related_technical_project(
            project_type,
            related_tech,
            instance=self.instance,
        )

        if parent_project is not None and org_unit is not None and org_unit.pk != parent_project.org_unit_id:
            raise serializers.ValidationError(
                {"org_unit_id": _("A Part project must share its parent Program's owning org_unit.")}
            )

        if self.instance is None and org_unit is not None:
            attrs["season"] = ProjectService.season_for_new_project(parent_project, attrs.get("season"))
            ProjectService.validate_org_unit_ownership(project_type, hierarchy_role, org_unit, parent_project)
            if attrs.get("status") in LAUNCHED_STATUSES and attrs.get("project_manager") is None:
                raise serializers.ValidationError(
                    {
                        "project_manager_id": _(
                            "A designated project_manager_id is required when creating an active or launched project."
                        )
                    }
                )

        if (
            self.instance is None
            and project_type == ProjectType.TECHNICAL
            and hierarchy_role == ProjectHierarchyRole.PROGRAM
            and org_unit is not None
            and org_unit.type == OrgUnitType.TECHNICAL_TEAM
            and attrs.get("project_manager") is None
        ):
            raise serializers.ValidationError(
                {
                    "project_manager_id": _(
                        "A Technical Program requires a Team Lead (Project Manager) assigned to its Team Board."
                    )
                }
            )

        return attrs


class ProjectTeamMemberSerializer(serializers.ModelSerializer):
    """Scoped ProjectMember representation (PII-safe MemberSummarySerializer)."""

    member = MemberSummarySerializer(read_only=True)
    role_ref = RoleSerializer(read_only=True, allow_null=True)
    org_unit = OrgUnitSummarySerializer(read_only=True, allow_null=True)
    subsystem = SubsystemBriefSerializer(read_only=True, allow_null=True)
    assigned_by = MemberSummarySerializer(read_only=True, allow_null=True)
    source_project = ProjectRelationSummarySerializer(source="project", read_only=True)
    is_from_part = serializers.SerializerMethodField()

    class Meta:
        model = ProjectMember
        fields = [
            "id",
            "member",
            "role",
            "role_ref",
            "scope_type",
            "org_unit",
            "subsystem",
            "is_project_manager",
            "assigned_by",
            "source_project",
            "is_from_part",
            "start_date",
            "end_date",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_is_from_part(self, obj) -> bool:
        parent_id = self.context.get("parent_project_id")
        return parent_id is not None and obj.project_id != parent_id


class ProjectMemberWriteSerializer(serializers.Serializer):
    member_id = serializers.PrimaryKeyRelatedField(
        source="member", queryset=Member.objects.all()
    )
    role = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    role_ref_id = serializers.PrimaryKeyRelatedField(
        source="role_ref", queryset=Role.objects.all(), required=False, allow_null=True
    )
    scope_type = serializers.ChoiceField(
        choices=ProjectMemberScope.choices, required=False, default=ProjectMemberScope.PROJECT
    )
    org_unit_id = serializers.PrimaryKeyRelatedField(
        source="org_unit", queryset=OrgUnit.objects.all(), required=False, allow_null=True
    )
    subsystem_id = serializers.PrimaryKeyRelatedField(
        source="subsystem", queryset=Subsystem.objects.all(), required=False, allow_null=True
    )
    is_project_manager = serializers.BooleanField(required=False, default=False)
    replace_project_manager = serializers.BooleanField(required=False, default=False)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False, default=True)


class ProjectMemberUpdateSerializer(serializers.Serializer):
    """PATCH payload for a ProjectMember assignment (member identity is immutable)."""

    role = serializers.CharField(max_length=150, required=False, allow_blank=True)
    role_ref_id = serializers.PrimaryKeyRelatedField(
        source="role_ref", queryset=Role.objects.all(), required=False, allow_null=True
    )
    scope_type = serializers.ChoiceField(choices=ProjectMemberScope.choices, required=False)
    org_unit_id = serializers.PrimaryKeyRelatedField(
        source="org_unit", queryset=OrgUnit.objects.all(), required=False, allow_null=True
    )
    subsystem_id = serializers.PrimaryKeyRelatedField(
        source="subsystem", queryset=Subsystem.objects.all(), required=False, allow_null=True
    )
    is_project_manager = serializers.BooleanField(required=False)
    replace_project_manager = serializers.BooleanField(required=False, default=False)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class ProjectDetailSerializer(ProjectSerializer):
    """A project with its current team (people taking part, with their scoped role in it)."""

    team = serializers.SerializerMethodField()
    task_departments = serializers.SerializerMethodField(
        help_text="The departments the viewer may give a task of this project to."
    )
    related_club_projects = ProjectRelationSummarySerializer(many=True, read_only=True)

    class Meta(ProjectSerializer.Meta):
        fields = ProjectSerializer.Meta.fields + ["team", "task_departments", "related_club_projects"]

    @extend_schema_field(OrgUnitSummarySerializer(many=True))
    def get_task_departments(self, project):
        ids = work_access_for(self.context["request"]).department_choices(project)
        return OrgUnitSummarySerializer(
            OrgUnit.objects.filter(pk__in=ids, is_active=True).order_by("name"), many=True
        ).data

    @extend_schema_field(ProjectTeamMemberSerializer(many=True))
    def get_team(self, project):
        if project.is_program:
            team = (
                ProjectMember.objects.filter(
                    Q(project_id=project.id) | Q(project__parent_project_id=project.id),
                    is_active=True,
                    end_date__isnull=True,
                )
                .select_related(
                    "project",
                    "member",
                    "role_ref",
                    "role_ref__permission_group",
                    "org_unit",
                    "subsystem",
                    "assigned_by",
                )
                .annotate(
                    _is_direct=Case(
                        When(project_id=project.id, then=Value(0)),
                        default=Value(1),
                        output_field=IntegerField(),
                    )
                )
                .order_by(
                    "_is_direct",
                    "project__name",
                    "-is_project_manager",
                    "member__last_name",
                    "member__first_name",
                    "id",
                )
            )
            return ProjectTeamMemberSerializer(
                team, many=True, context={**self.context, "parent_project_id": project.id}
            ).data

        team = getattr(project, "current_team", None)
        if team is None:  # not prefetched (after a write)
            team = (
                project.members.filter(is_active=True, end_date__isnull=True)
                .select_related(
                    "project",
                    "member",
                    "role_ref",
                    "role_ref__permission_group",
                    "org_unit",
                    "subsystem",
                    "assigned_by",
                )
                .order_by("-is_project_manager", "member__last_name", "member__first_name")
            )
        return ProjectTeamMemberSerializer(
            team, many=True, context={**self.context, "parent_project_id": project.id}
        ).data
