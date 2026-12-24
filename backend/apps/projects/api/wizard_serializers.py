"""Contract-first DRF serializers for the Project Creation Wizard API (/api/projects/wizard/*)."""
from rest_framework import serializers

from apps.members.serializers import OrgUnitSerializer, PermissionGroupSerializer, RoleSerializer
from apps.projects.models import (
    ProjectHierarchyRole,
    ProjectStatus,
    ProjectType,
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


class WizardTechnicalProgramSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    project_type = serializers.ChoiceField(choices=ProjectType.choices)
    hierarchy_role = serializers.ChoiceField(choices=ProjectHierarchyRole.choices)
    org_unit_id = serializers.IntegerField()
    org_unit__code = serializers.CharField(allow_null=True)
    org_unit__name = serializers.CharField()
    season_id = serializers.IntegerField(allow_null=True)
    status = serializers.CharField()
    department_ids = serializers.ListField(child=serializers.IntegerField())
    role_ids = serializers.ListField(child=serializers.IntegerField())
    member_ids = serializers.ListField(child=serializers.IntegerField())


class WizardTechnicalProjectOptionSerializer(serializers.Serializer):
    """Any Technical project (Program or Part) available for Club 'Related to'."""

    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    project_type = serializers.ChoiceField(choices=ProjectType.choices)
    hierarchy_role = serializers.ChoiceField(choices=ProjectHierarchyRole.choices)
    parent_project_id = serializers.IntegerField(allow_null=True)
    parent_project_name = serializers.CharField(allow_null=True)
    org_unit_id = serializers.IntegerField()
    org_unit_name = serializers.CharField()
    status = serializers.CharField()


class WizardBlueprintProjectSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    project_type = serializers.ChoiceField(choices=ProjectType.choices)
    hierarchy_role = serializers.ChoiceField(choices=ProjectHierarchyRole.choices)
    org_unit_id = serializers.IntegerField()
    org_unit_name = serializers.CharField()
    subsystems_tree = serializers.ListField(child=serializers.DictField())


class WizardSubsystemLifecycleStepSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    step_order = serializers.IntegerField()
    name = serializers.CharField()
    is_validation_step = serializers.BooleanField()
    is_custom = serializers.BooleanField()


class WizardSubsystemActiveMemberSerializer(serializers.Serializer):
    member_id = serializers.IntegerField()
    member_level = serializers.CharField()


class WizardExistingSubsystemSerializer(serializers.Serializer):
    """Existing subsystem blueprint record grouped by owning technical department in the UI."""

    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    description = serializers.CharField()
    project_id = serializers.IntegerField()
    project_name = serializers.CharField()
    org_unit_id = serializers.IntegerField()
    org_unit_name = serializers.CharField()
    parent_subsystem_id = serializers.IntegerField(allow_null=True)
    status = serializers.CharField()
    lifecycle_steps = WizardSubsystemLifecycleStepSummarySerializer(many=True)
    active_members = WizardSubsystemActiveMemberSerializer(many=True)


class WizardDepartmentMemberSerializer(serializers.Serializer):
    """Active non-alumni member membership belonging to an existing org unit (for 1-click dept loading)."""

    member_id = serializers.IntegerField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    email = serializers.CharField(allow_blank=True, help_text="Empty unless the viewer is a club admin.")
    role_id = serializers.IntegerField()
    role_name = serializers.CharField()
    role_type = serializers.CharField()
    member_level = serializers.CharField(allow_null=True)


class WizardTeamBoardDepartmentDefaultSerializer(serializers.Serializer):
    name = serializers.CharField()
    short_name = serializers.CharField()
    type = serializers.CharField()


class WizardTeamBoardRoleDefaultSerializer(serializers.Serializer):
    name = serializers.CharField()
    role_type = serializers.CharField()
    scope = serializers.CharField()
    permission_group_id = serializers.IntegerField()
    permission_group_name = serializers.CharField()
    default_scope_level = serializers.CharField()
    can_be_project_manager = serializers.BooleanField()
    is_leadership = serializers.BooleanField()
    mandatory = serializers.BooleanField()


class WizardProgramTeamBoardDefaultsSerializer(serializers.Serializer):
    department = WizardTeamBoardDepartmentDefaultSerializer()
    team_lead_role = WizardTeamBoardRoleDefaultSerializer()
    team_manager_role = WizardTeamBoardRoleDefaultSerializer()


class WizardRightsSerializer(serializers.Serializer):
    """What the viewer may create with the wizard."""

    can_create_programs = serializers.BooleanField()
    can_create_parts = serializers.BooleanField()
    can_create_club_projects = serializers.BooleanField()
    can_create_units = serializers.BooleanField()
    can_create_roles = serializers.BooleanField()
    can_name_manager = serializers.BooleanField()
    unit_ids = serializers.ListField(child=serializers.IntegerField())
    member_unit_ids = serializers.ListField(child=serializers.IntegerField())
    assignable_role_ids = serializers.ListField(child=serializers.IntegerField())


class WizardBootstrapResponseSerializer(serializers.Serializer):
    rights = WizardRightsSerializer()
    seasons = WizardSeasonSerializer(many=True)
    org_units = serializers.ListField(child=serializers.DictField())
    defaults = WizardDefaultsSerializer()
    program_team_board_defaults = WizardProgramTeamBoardDefaultsSerializer()
    programs = WizardTechnicalProgramSerializer(many=True)
    technical_programs = WizardTechnicalProgramSerializer(many=True)
    technical_projects = WizardTechnicalProjectOptionSerializer(many=True)
    blueprint_projects = WizardBlueprintProjectSerializer(many=True)
    existing_subsystems = WizardExistingSubsystemSerializer(many=True)
    department_roles = serializers.DictField(
        child=serializers.ListField(child=serializers.IntegerField())
    )
    department_members = serializers.DictField(
        child=WizardDepartmentMemberSerializer(many=True)
    )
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
    preview_tree = serializers.DictField()


class WizardValidateInputSerializer(serializers.Serializer):
    target_status = serializers.ChoiceField(
        choices=[(ProjectStatus.PLANNED, "Planned"), (ProjectStatus.ACTIVE, "Active")],
        required=False,
        help_text="The status the project will be created with (an active project needs its manager).",
    )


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
