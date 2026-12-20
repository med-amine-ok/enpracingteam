"""Contract-first DRF serializers for the Project Creation Wizard API (/api/projects/wizard/*)."""
from rest_framework import serializers

from apps.members.serializers import OrgUnitSerializer, PermissionGroupSerializer, RoleSerializer
from apps.projects.models import (
    ProjectStatus,
    ProjectWizardDraft,
    WizardWorkflowType,
)
from apps.projects.serializers import ProjectSerializer
from apps.projects.services.wizard_service import WORKFLOW_STEPS_BY_TYPE
from apps.subsystems.serializers import LifecycleStepSerializer


class WizardSeasonSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    year = serializers.IntegerField()
    label = serializers.CharField()
    is_active = serializers.BooleanField()


class WizardDefaultsSerializer(serializers.Serializer):
    root_org_unit_id = serializers.IntegerField(allow_null=True)
    project_department_id = serializers.IntegerField(allow_null=True)
    default_technical_parent_id = serializers.IntegerField(allow_null=True)
    fs_team_id = serializers.IntegerField(allow_null=True)


class WizardTechnicalProgramSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    category = serializers.CharField()
    org_unit_id = serializers.IntegerField()
    org_unit__code = serializers.CharField(allow_null=True)
    org_unit__name = serializers.CharField()
    season_id = serializers.IntegerField(allow_null=True)
    status = serializers.CharField()


class WizardBlueprintProjectSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    category = serializers.CharField()
    project_kind = serializers.CharField()
    org_unit_id = serializers.IntegerField()
    org_unit_name = serializers.CharField()
    subsystems_tree = serializers.ListField(child=serializers.DictField())


class WizardBootstrapResponseSerializer(serializers.Serializer):
    seasons = WizardSeasonSerializer(many=True)
    org_units = serializers.ListField(child=serializers.DictField())
    defaults = WizardDefaultsSerializer()
    technical_programs = WizardTechnicalProgramSerializer(many=True)
    blueprint_projects = WizardBlueprintProjectSerializer(many=True)
    lifecycle_steps = LifecycleStepSerializer(many=True)
    roles = RoleSerializer(many=True)
    permission_groups = PermissionGroupSerializer(many=True)
    workflow_steps = serializers.DictField(child=serializers.ListField(child=serializers.CharField()))


class WizardDraftSerializer(serializers.ModelSerializer):
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    created_by_name = serializers.SerializerMethodField()
    committed_project_id = serializers.IntegerField(read_only=True, allow_null=True)
    committed_project_name = serializers.SerializerMethodField()
    allowed_steps = serializers.SerializerMethodField()

    class Meta:
        model = ProjectWizardDraft
        fields = [
            "id",
            "created_by_id",
            "created_by_email",
            "created_by_name",
            "workflow_type",
            "status",
            "current_step",
            "allowed_steps",
            "version",
            "payload",
            "committed_project_id",
            "committed_project_name",
            "commit_summary",
            "committed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_created_by_name(self, obj) -> str:
        full = f"{obj.created_by.first_name} {obj.created_by.last_name}".strip()
        return full or obj.created_by.email

    def get_committed_project_name(self, obj) -> str | None:
        return obj.committed_project.name if obj.committed_project_id and obj.committed_project else None

    def get_allowed_steps(self, obj) -> list[str]:
        return list(WORKFLOW_STEPS_BY_TYPE.get(obj.workflow_type, ()))


class WizardDraftCreateSerializer(serializers.Serializer):
    workflow_type = serializers.ChoiceField(
        choices=WizardWorkflowType.choices, default=WizardWorkflowType.CLUB
    )
    payload = serializers.DictField(required=False, default=dict)


class WizardStepIssueSerializer(serializers.Serializer):
    step_key = serializers.CharField()
    item_ref = serializers.CharField(allow_null=True)
    field = serializers.CharField()
    message = serializers.CharField()


class WizardStepUpdateSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    data = serializers.DictField()


class WizardStepUpdateResponseSerializer(serializers.Serializer):
    draft = WizardDraftSerializer()
    step_errors = WizardStepIssueSerializer(many=True)
    step_warnings = WizardStepIssueSerializer(many=True)


class WizardConflictResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()
    current_version = serializers.IntegerField(allow_null=True)


class WizardCheckEmailsSerializer(serializers.Serializer):
    emails = serializers.ListField(
        child=serializers.CharField(max_length=254),
        required=False,
        allow_empty=True,
    )


class WizardEmailMatchSerializer(serializers.Serializer):
    email = serializers.CharField()
    member_id = serializers.IntegerField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    is_active = serializers.BooleanField()


class WizardCheckEmailsResponseSerializer(serializers.Serializer):
    existing = WizardEmailMatchSerializer(many=True)
    available = serializers.ListField(child=serializers.CharField())
    invalid = serializers.ListField(child=serializers.CharField())


class WizardValidationResponseSerializer(serializers.Serializer):
    is_valid = serializers.BooleanField()
    errors = WizardStepIssueSerializer(many=True)
    errors_by_step = serializers.DictField(child=WizardStepIssueSerializer(many=True))
    warnings = WizardStepIssueSerializer(many=True)
    creation_summary = serializers.DictField()


class WizardCommitInputSerializer(serializers.Serializer):
    target_status = serializers.ChoiceField(
        choices=[
            (ProjectStatus.PLANNED, "Planned"),
            (ProjectStatus.ACTIVE, "Active"),
        ],
        required=False,
        default=ProjectStatus.ACTIVE,
    )
    send_invitation_emails = serializers.BooleanField(required=False, default=True)


class WizardCommitResponseSerializer(serializers.Serializer):
    idempotent_replay = serializers.BooleanField()
    project = ProjectSerializer()
    summary = serializers.DictField()


# Keep unused import referenced only for clarity if needed.
_ = OrgUnitSerializer
