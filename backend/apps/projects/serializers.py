import re

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.members.models import Member, OrgUnit, Role
from apps.members.serializers import MemberSummarySerializer, OrgUnitSummarySerializer, RoleSerializer
from apps.members.services import GroupSyncService
from apps.task_management.models import Season

from .access import work_access_for
from .health import ProjectHealth, project_health
from .models import Project, ProjectKind, ProjectMember, ProjectMemberScope
from .services import (
    PROJECT_DEPARTMENT,
    PROJECT_MANAGER_ROLE,
    ProjectMemberService,
    ProjectService,
    give_manager_role,
)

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
        fields = ["id", "name", "category"]


class ProjectRelationSummarySerializer(serializers.ModelSerializer):
    """Lightweight non-recursive summary for parent_project and sub_projects."""

    class Meta:
        model = Project
        fields = ["id", "code", "key", "name", "category", "project_kind", "status", "progress"]
        read_only_fields = fields


class ProjectPermissionsSerializer(serializers.Serializer):
    edit = serializers.BooleanField(help_text="May change name, description, status and dates.")
    create_task = serializers.BooleanField(help_text="May create tasks in this project.")
    estimate_tasks = serializers.BooleanField(
        help_text="Sets the points and dates of its tasks outside a subsystem (see the subsystem's permissions)."
    )


class ProjectDeleteBlockedSerializer(serializers.Serializer):
    detail = serializers.CharField()
    blocking_relations = serializers.DictField(child=serializers.IntegerField())


class ProjectSerializer(serializers.ModelSerializer):
    code = serializers.SlugField(max_length=100, required=False, allow_null=True, allow_blank=True)
    project_kind = serializers.ChoiceField(choices=ProjectKind.choices, required=False)
    parent_project = ProjectRelationSummarySerializer(read_only=True, allow_null=True)
    parent_project_id = serializers.PrimaryKeyRelatedField(
        source="parent_project",
        queryset=Project.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    sub_projects = ProjectRelationSummarySerializer(many=True, read_only=True)
    org_unit = OrgUnitSummarySerializer(read_only=True)
    org_unit_id = serializers.PrimaryKeyRelatedField(
        source="org_unit", queryset=OrgUnit.objects.filter(is_active=True), write_only=True
    )
    departments = OrgUnitSummarySerializer(many=True, read_only=True)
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
    tasks_total = serializers.IntegerField(read_only=True)
    tasks_done = serializers.IntegerField(read_only=True)
    tasks_blocked = serializers.IntegerField(read_only=True)
    tasks_overdue = serializers.IntegerField(read_only=True, help_text="Open tasks past their due date.")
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
            "category",
            "project_kind",
            "parent_project",
            "parent_project_id",
            "sub_projects",
            "status",
            "progress",
            "description",
            "start_date",
            "end_date",
            "season_id",
            "org_unit",
            "org_unit_id",
            "departments",
            "department_ids",
            "participating_departments",
            "project_manager",
            "project_manager_id",
            "tasks_total",
            "tasks_done",
            "tasks_blocked",
            "tasks_overdue",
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
        prev_pm_id = getattr(self.instance, "project_manager_id", None) if self.instance is not None else None
        prev_status = getattr(self.instance, "status", None) if self.instance is not None else None
        departments_provided = "departments" in self.validated_data
        departments = self.validated_data.get("departments") if departments_provided else None
        try:
            with transaction.atomic():
                project = super().save(**kwargs)
                if departments_provided and departments is not None:
                    ProjectService.sync_departments(project, departments)
                if "project_manager" in self.validated_data:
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
        if project.project_kind == ProjectKind.TECHNICAL_PROGRAM:
            for child in project.sub_projects.all():
                dept_ids.update(p.org_unit_id for p in child.department_participations.all())
        return sorted(dept_ids)

    @extend_schema_field(serializers.ChoiceField(choices=ProjectHealth.choices))
    def get_health(self, project):
        """In preparation, on track, at risk, on hold, completed (apps/projects/health.py)."""
        return project_health(project, timezone.localdate())

    @extend_schema_field(ProjectPermissionsSerializer)
    def get_permissions(self, project):
        access = work_access_for(self.context["request"])
        return {
            "edit": access.can_edit_project(project),
            "create_task": access.can_create_task(project),
            "estimate_tasks": access.validates(project),
        }

    def get_can_delete(self, project) -> bool:
        return work_access_for(self.context["request"]).can_delete_project(project)

    def get_can_manage_team(self, project) -> bool:
        return work_access_for(self.context["request"]).can_manage_team(project)

    def validate(self, attrs):
        access = work_access_for(self.context["request"])
        if self.instance is not None and not access.is_admin and {"org_unit", "project_manager"} & attrs.keys():
            raise PermissionDenied(_("Only club admins can change the owning unit or the project manager."))
        if self.instance is None and not access.is_admin:
            # A leader creates a project for a unit they lead; the Board names project managers (charter art. 6).
            if attrs.get("org_unit") is not None and attrs["org_unit"].pk not in access.project_unit_ids():
                raise serializers.ValidationError(
                    {"org_unit_id": _("You may only create projects for a unit you lead.")}
                )
            if attrs.get("project_manager") is not None:
                raise serializers.ValidationError(
                    {"project_manager_id": _("Only club admins name a project manager.")}
                )

        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": _("The end date cannot be before the start date.")})

        # Validate hierarchy & kind compatibility (inferring project_kind when omitted).
        category = attrs.get("category", getattr(self.instance, "category", None))
        parent_project = attrs.get("parent_project", getattr(self.instance, "parent_project", None))
        if "project_kind" in attrs:
            project_kind = attrs["project_kind"]
        elif self.instance is None or ("category" in attrs and attrs["category"] != self.instance.category):
            project_kind = Project.infer_project_kind(category, parent_project=parent_project)
            attrs["project_kind"] = project_kind
        else:
            project_kind = self.instance.project_kind

        if category is not None:
            ProjectService.validate_category_and_kind(
                category, project_kind, parent_project, instance=self.instance
            )

        org_unit = attrs.get("org_unit", getattr(self.instance, "org_unit", None))
        if parent_project is not None and org_unit is not None and org_unit.pk != parent_project.org_unit_id:
            raise serializers.ValidationError(
                {"org_unit_id": _("A technical program part must share its parent program's owning org_unit.")}
            )

        return attrs


class ProjectTeamMemberSerializer(serializers.ModelSerializer):
    """Scoped ProjectMember representation (PII-safe MemberSummarySerializer)."""

    member = MemberSummarySerializer(read_only=True)
    role_ref = RoleSerializer(read_only=True, allow_null=True)
    org_unit = OrgUnitSummarySerializer(read_only=True, allow_null=True)
    assigned_by = MemberSummarySerializer(read_only=True, allow_null=True)

    class Meta:
        model = ProjectMember
        fields = [
            "id",
            "member",
            "role",
            "role_ref",
            "scope_type",
            "org_unit",
            "is_project_manager",
            "assigned_by",
            "start_date",
            "end_date",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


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

    class Meta(ProjectSerializer.Meta):
        fields = ProjectSerializer.Meta.fields + ["team", "task_departments"]

    @extend_schema_field(OrgUnitSummarySerializer(many=True))
    def get_task_departments(self, project):
        ids = work_access_for(self.context["request"]).department_choices(project)
        return OrgUnitSummarySerializer(
            OrgUnit.objects.filter(pk__in=ids, is_active=True).order_by("name"), many=True
        ).data

    @extend_schema_field(ProjectTeamMemberSerializer(many=True))
    def get_team(self, project):
        team = getattr(project, "current_team", None)
        if team is None:  # not prefetched (after a write)
            team = (
                project.members.filter(is_active=True, end_date__isnull=True)
                .select_related("member", "role_ref", "role_ref__permission_group", "org_unit", "assigned_by")
                .order_by("-is_project_manager", "member__last_name", "member__first_name")
            )
        return ProjectTeamMemberSerializer(team, many=True).data
