"""Unified DRF serializers for apps.subsystems (backward-compatible + Phase 3 full engine)."""
from __future__ import annotations

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.members.serializers import MemberSummarySerializer, OrgUnitSummarySerializer
from apps.projects.access import work_access_for
from apps.projects.models import ProjectCategory
from apps.projects.serializers import ProjectSummarySerializer

from .models import (
    LifecycleStep,
    MemberLevel,
    MemberSubsystem,
    Subsystem,
    SubsystemStatus,
    SubsystemStatusHistory,
)
from .permissions import can_manage_subsystem_dept
from .services.lifecycle_service import LifecycleService


def member_display_name(member) -> str | None:
    if member is None:
        return None
    full = f"{member.first_name} {member.last_name}".strip()
    return full or None


# ------------------------------------------------------------------
# Lifecycle Steps & Step State Helpers
# ------------------------------------------------------------------


class LifecycleStepSerializer(serializers.ModelSerializer):
    # In the reader's language for a standard step, as typed for custom/renamed steps.
    name = serializers.CharField(source="display_name", read_only=True)
    raw_name = serializers.CharField(source="name", read_only=True)
    project_id = serializers.IntegerField(read_only=True, allow_null=True)
    is_custom = serializers.BooleanField(read_only=True)

    class Meta:
        model = LifecycleStep
        fields = [
            "id",
            "step_order",
            "name",
            "raw_name",
            "project_id",
            "is_custom",
            "is_system_seeded",
            "requires_validation",
            "is_validation_step",
            "applies_to_ic",
            "applies_to_ev",
            "created_at",
        ]
        read_only_fields = fields


class LifecycleStepCreateSerializer(serializers.Serializer):
    step_order = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=150)
    is_validation_step = serializers.BooleanField(required=False, default=False)
    requires_validation = serializers.BooleanField(required=False)
    applies_to_ic = serializers.BooleanField(required=False, default=True)
    applies_to_ev = serializers.BooleanField(required=False, default=True)


class LifecycleStepUpdateSerializer(serializers.Serializer):
    step_order = serializers.IntegerField(min_value=1, required=False)
    name = serializers.CharField(max_length=150, required=False)
    is_validation_step = serializers.BooleanField(required=False)
    requires_validation = serializers.BooleanField(required=False)
    applies_to_ic = serializers.BooleanField(required=False)
    applies_to_ev = serializers.BooleanField(required=False)


class SubsystemLifecycleStepInputSerializer(serializers.Serializer):
    lifecycle_step_id = serializers.IntegerField(required=False, allow_null=True)
    temp_id = serializers.CharField(max_length=100, required=False, allow_blank=True)
    name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    step_order = serializers.IntegerField(min_value=1, required=False)
    is_validation_step = serializers.BooleanField(required=False)
    is_validation_step_override = serializers.BooleanField(required=False, allow_null=True)


class SubsystemCustomLifecycleStepCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    step_order = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    is_validation_step = serializers.BooleanField(required=False, default=False)
    temp_id = serializers.CharField(max_length=100, required=False, allow_blank=True)


class SubsystemLifecycleStepsSetSerializer(serializers.Serializer):
    use_default = serializers.BooleanField(required=False, default=False)
    steps = SubsystemLifecycleStepInputSerializer(many=True, required=False)
    custom_steps = SubsystemCustomLifecycleStepCreateSerializer(many=True, required=False)

    def validate(self, attrs):
        if not attrs.get("use_default") and not attrs.get("steps") and not attrs.get("custom_steps"):
            raise serializers.ValidationError(
                {
                    "steps": [
                        "Provide 'use_default': true, a non-empty 'steps' list, and/or 'custom_steps'."
                    ]
                }
            )
        return attrs


def steps_for(project, steps):
    """Fallback for uninitialized subsystems: global steps that apply to IC or EV; all otherwise."""
    if project.category == ProjectCategory.IC:
        return [step for step in steps if step.applies_to_ic]
    if project.category == ProjectCategory.EV:
        return [step for step in steps if step.applies_to_ev]
    return list(steps)


def waiting_for(step, steps, progress):
    """The earlier step that needs validation and is not done yet: `step` waits for it (or None)."""
    for earlier in steps:
        if earlier.step_order >= step.step_order:
            return None
        row = progress.get(earlier.pk)
        if earlier.requires_validation and not (row and row.is_complete):
            return earlier
    return None


def waiting_for_progress_row(target_row, ordered_rows):
    """Row-aware validation gate check supporting custom ordering and validation overrides."""
    for earlier in ordered_rows:
        if earlier.step_order >= target_row.step_order:
            return None
        if earlier.effective_is_validation_step and not earlier.is_complete:
            return earlier
    return None


class StepStateSerializer(serializers.Serializer):
    """One lifecycle step of a subsystem: done or not, by whom, and what the viewer may do."""

    step = LifecycleStepSerializer()
    step_order = serializers.IntegerField()
    is_validation_step = serializers.BooleanField()
    is_validation_step_override = serializers.BooleanField(allow_null=True)
    is_complete = serializers.BooleanField()
    completed_at = serializers.DateTimeField(allow_null=True)
    validated_by = MemberSummarySerializer(allow_null=True)
    notes = serializers.CharField(allow_blank=True)
    waiting_for = serializers.IntegerField(
        allow_null=True, help_text="Order of the validation step this step waits for (it cannot be done before)."
    )
    can_tick = serializers.BooleanField(help_text="The viewer may tick or untick this step.")


class SubsystemStepProgressItemSerializer(serializers.Serializer):
    """Flat schema for a subsystem's configured lifecycle step + progress state."""

    id = serializers.IntegerField(allow_null=True)
    subsystem_id = serializers.IntegerField()
    lifecycle_step_id = serializers.IntegerField()
    step_order = serializers.IntegerField()
    step_name = serializers.CharField()
    raw_step_name = serializers.CharField()
    is_custom = serializers.BooleanField()
    default_is_validation_step = serializers.BooleanField()
    is_validation_step_override = serializers.BooleanField(allow_null=True)
    is_validation_step = serializers.BooleanField()
    is_complete = serializers.BooleanField()
    completed_at = serializers.DateTimeField(allow_null=True)
    validated_by_id = serializers.IntegerField(allow_null=True)
    validated_by_name = serializers.CharField(allow_null=True)
    notes = serializers.CharField(allow_blank=True)
    updated_at = serializers.DateTimeField(allow_null=True)


class SubsystemStepToggleResponseSerializer(SubsystemStepProgressItemSerializer):
    subsystem_status = serializers.ChoiceField(choices=SubsystemStatus.choices)


class SubsystemStepsConfigResponseSerializer(serializers.Serializer):
    subsystem_id = serializers.IntegerField()
    project_id = serializers.IntegerField()
    can_configure = serializers.BooleanField()
    step_progress = SubsystemStepProgressItemSerializer(many=True)
    available_steps = LifecycleStepSerializer(many=True)


class SubsystemCustomStepCreatedSerializer(serializers.Serializer):
    step = LifecycleStepSerializer()
    progress = SubsystemStepProgressItemSerializer()


class StepUpdateSerializer(serializers.Serializer):
    is_complete = serializers.BooleanField()
    notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class SubsystemStepToggleSerializer(serializers.Serializer):
    """If `is_complete` is omitted, the view toggles the current completion state."""

    is_complete = serializers.BooleanField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=2000)


def serialize_progress_row(row) -> dict:
    step = row.lifecycle_step
    return {
        "id": row.id,
        "subsystem_id": row.subsystem_id,
        "lifecycle_step_id": row.lifecycle_step_id,
        "step_order": row.step_order,
        "step_name": step.display_name,
        "raw_step_name": step.name,
        "is_custom": step.project_id is not None,
        "default_is_validation_step": bool(step.is_validation_step or step.requires_validation),
        "is_validation_step_override": row.is_validation_step_override,
        "is_validation_step": row.effective_is_validation_step,
        "is_complete": row.is_complete,
        "completed_at": row.completed_at,
        "validated_by_id": row.validated_by_id,
        "validated_by_name": member_display_name(row.validated_by),
        "notes": row.notes,
        "updated_at": row.updated_at,
    }


# ------------------------------------------------------------------
# MemberSubsystem Assignments, Transitions & History (PII-Safe)
# ------------------------------------------------------------------


class SubsystemAssignmentSerializer(serializers.ModelSerializer):
    member = MemberSummarySerializer(read_only=True)

    class Meta:
        model = MemberSubsystem
        fields = ["member", "member_level"]


class MemberSubsystemSerializer(serializers.ModelSerializer):
    """Full assignment record without exposing personal email/phone (SEC-08 PII safe)."""

    subsystem_code = serializers.CharField(source="subsystem.code", read_only=True, allow_null=True)
    subsystem_name = serializers.CharField(source="subsystem.name", read_only=True)
    member = MemberSummarySerializer(read_only=True)
    member_full_name = serializers.SerializerMethodField()
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = MemberSubsystem
        fields = [
            "id",
            "subsystem_id",
            "subsystem_code",
            "subsystem_name",
            "member_id",
            "member",
            "member_full_name",
            "member_level",
            "start_date",
            "end_date",
            "is_active",
            "note",
            "created_at",
        ]
        read_only_fields = fields

    def get_member_full_name(self, obj) -> str | None:
        return member_display_name(obj.member)


class MemberSubsystemAssignSerializer(serializers.Serializer):
    member_id = serializers.IntegerField()
    member_level = serializers.ChoiceField(choices=MemberLevel.choices, default=MemberLevel.MAIN)
    start_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class MemberSubsystemUpdateSerializer(serializers.Serializer):
    member_level = serializers.ChoiceField(choices=MemberLevel.choices, required=False)
    start_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)


class MemberSubsystemUnassignSerializer(serializers.Serializer):
    end_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class MemberSubsystemTransitionSerializer(serializers.Serializer):
    to_subsystem_id = serializers.IntegerField()
    member_level = serializers.ChoiceField(
        choices=MemberLevel.choices, required=False, allow_null=True
    )
    transition_date = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class MemberSubsystemTransitionResponseSerializer(serializers.Serializer):
    ended_assignment = MemberSubsystemSerializer()
    new_assignment = MemberSubsystemSerializer()


class MemberSubsystemHistoryEntrySerializer(serializers.Serializer):
    assignment_id = serializers.IntegerField()
    subsystem_id = serializers.IntegerField()
    subsystem_code = serializers.CharField(allow_null=True)
    subsystem_name = serializers.CharField()
    project_id = serializers.IntegerField()
    project_name = serializers.CharField()
    org_unit_id = serializers.IntegerField()
    org_unit_name = serializers.CharField()
    member_level = serializers.ChoiceField(choices=MemberLevel.choices)
    start_date = serializers.DateField(allow_null=True)
    end_date = serializers.DateField(allow_null=True)
    is_active = serializers.BooleanField()
    note = serializers.CharField(allow_blank=True)
    current_subsystem_status = serializers.ChoiceField(choices=SubsystemStatus.choices)
    subsystem_status_at_end = serializers.ChoiceField(
        choices=SubsystemStatus.choices, allow_null=True
    )
    completed_steps = serializers.IntegerField()
    total_steps = serializers.IntegerField()
    progress_pct = serializers.FloatField()


class MemberSubsystemHistoryResponseSerializer(serializers.Serializer):
    member_id = serializers.IntegerField()
    member_full_name = serializers.CharField(allow_null=True)
    active_count = serializers.IntegerField()
    active_incomplete_count = serializers.IntegerField()
    history = MemberSubsystemHistoryEntrySerializer(many=True)


# ------------------------------------------------------------------
# Subsystem Status History
# ------------------------------------------------------------------


class SubsystemStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = SubsystemStatusHistory
        fields = [
            "id",
            "subsystem_id",
            "from_status",
            "to_status",
            "source",
            "changed_by_id",
            "changed_by_name",
            "reason",
            "changed_at",
        ]
        read_only_fields = fields

    def get_changed_by_name(self, obj) -> str | None:
        return member_display_name(obj.changed_by)


# ------------------------------------------------------------------
# Subsystems (List, Detail, Tree, Create, Update, Status, Clone)
# ------------------------------------------------------------------


class SubsystemPermissionsSerializer(serializers.Serializer):
    edit = serializers.BooleanField(help_text="May change the status.")
    validate = serializers.BooleanField(help_text="May tick the steps that require a unit leader.")
    estimate_tasks = serializers.BooleanField(help_text="Sets the points and dates of its tasks (a leader).")


class SubsystemChildSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    status = serializers.ChoiceField(choices=SubsystemStatus.choices)
    completed_steps = serializers.IntegerField()
    total_steps = serializers.IntegerField()
    progress_pct = serializers.FloatField()
    active_members_count = serializers.IntegerField()


class SubsystemCountsSerializer(serializers.Serializer):
    children_count = serializers.IntegerField()
    documents_count = serializers.IntegerField()
    parts_count = serializers.IntegerField()
    purchase_requests_count = serializers.IntegerField()
    tasks_count = serializers.IntegerField()
    telemetry_sessions_count = serializers.IntegerField()


class SubsystemTreeNodeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    description = serializers.CharField(allow_blank=True)
    project_id = serializers.IntegerField()
    project_name = serializers.CharField()
    org_unit_id = serializers.IntegerField()
    org_unit_name = serializers.CharField()
    parent_subsystem_id = serializers.IntegerField(allow_null=True)
    status = serializers.ChoiceField(choices=SubsystemStatus.choices)
    completed_steps = serializers.IntegerField()
    total_steps = serializers.IntegerField()
    progress_pct = serializers.FloatField()
    active_members_count = serializers.IntegerField()
    children = serializers.ListField(child=serializers.DictField())


class SubsystemSerializer(serializers.ModelSerializer):
    """Unified list serializer: preserves 100% of Project A fields + adds Phase 3 rollups."""

    project = ProjectSummarySerializer(read_only=True)
    org_unit = OrgUnitSummarySerializer(read_only=True)
    parent_id = serializers.IntegerField(source="parent_subsystem_id", read_only=True, allow_null=True)
    parent_subsystem_id = serializers.IntegerField(read_only=True, allow_null=True)
    parent_subsystem_name = serializers.SerializerMethodField()
    members = serializers.SerializerMethodField()
    steps = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    completed_steps = serializers.SerializerMethodField()
    total_steps = serializers.SerializerMethodField()
    progress_pct = serializers.SerializerMethodField()
    active_members_count = serializers.SerializerMethodField()
    children_count = serializers.SerializerMethodField()

    class Meta:
        model = Subsystem
        fields = [
            "id",
            "code",
            "name",
            "description",
            "status",
            "project",
            "org_unit",
            "parent_id",
            "parent_subsystem_id",
            "parent_subsystem_name",
            "members",
            "steps",
            "permissions",
            "completed_steps",
            "total_steps",
            "progress_pct",
            "active_members_count",
            "children_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def _progress(self, subsystem) -> dict:
        progress_map = self.context.get("progress_map", {})
        if subsystem.id in progress_map:
            return progress_map[subsystem.id]
        rows = list(subsystem.step_progress.all())
        if rows:
            total = len(rows)
            done = sum(1 for r in rows if r.is_complete)
            return {
                "completed_steps": done,
                "total_steps": total,
                "progress_pct": round((done / total) * 100.0, 2) if total else 0.0,
            }
        steps = steps_for(subsystem.project, self.context.get("lifecycle_steps", []))
        return {"completed_steps": 0, "total_steps": len(steps), "progress_pct": 0.0}

    def get_parent_subsystem_name(self, subsystem) -> str | None:
        return subsystem.parent_subsystem.name if subsystem.parent_subsystem_id and subsystem.parent_subsystem else None

    @extend_schema_field(SubsystemAssignmentSerializer(many=True))
    def get_members(self, subsystem):
        current = [row for row in subsystem.member_assignments.all() if row.end_date is None]
        return SubsystemAssignmentSerializer(current, many=True).data

    @extend_schema_field(StepStateSerializer(many=True))
    def get_steps(self, subsystem):
        request = self.context["request"]
        access = work_access_for(request)
        user = request.user
        rows = sorted(subsystem.step_progress.all(), key=lambda r: (r.step_order, r.id))

        if rows:
            is_mgr = can_manage_subsystem_dept(user, subsystem.org_unit_id)
            states = []
            for row in rows:
                step = row.lifecycle_step
                waiting = waiting_for_progress_row(row, rows)
                is_val = row.effective_is_validation_step
                if is_val:
                    can_tick = is_mgr or access.can_validate(subsystem)
                else:
                    can_tick = (
                        is_mgr
                        or access.can_edit_subsystem(subsystem)
                        or subsystem.pk in access.subsystem_ids
                    )
                states.append(
                    {
                        "step": LifecycleStepSerializer(step).data,
                        "step_order": row.step_order,
                        "is_validation_step": is_val,
                        "is_validation_step_override": row.is_validation_step_override,
                        "is_complete": row.is_complete,
                        "completed_at": row.completed_at,
                        "validated_by": (
                            MemberSummarySerializer(row.validated_by).data if row.validated_by else None
                        ),
                        "notes": row.notes,
                        "waiting_for": waiting.step_order if waiting else None,
                        "can_tick": can_tick,
                    }
                )
            return states

        # Legacy fallback when a Subsystem has no explicit SubsystemStepProgress rows yet.
        steps = steps_for(subsystem.project, self.context.get("lifecycle_steps", []))
        progress = {}
        states = []
        for step in steps:
            waiting = waiting_for(step, steps, progress)
            is_val = bool(step.requires_validation or step.is_validation_step)
            states.append(
                {
                    "step": LifecycleStepSerializer(step).data,
                    "step_order": step.step_order,
                    "is_validation_step": is_val,
                    "is_validation_step_override": None,
                    "is_complete": False,
                    "completed_at": None,
                    "validated_by": None,
                    "notes": "",
                    "waiting_for": waiting.step_order if waiting else None,
                    "can_tick": access.can_tick_step(subsystem, step),
                }
            )
        return states

    @extend_schema_field(SubsystemPermissionsSerializer)
    def get_permissions(self, subsystem):
        access = work_access_for(self.context["request"])
        return {
            "edit": access.can_edit_subsystem(subsystem),
            "validate": access.can_validate(subsystem),
            "estimate_tasks": access.validates(subsystem.project, subsystem),
        }

    def get_completed_steps(self, subsystem) -> int:
        return self._progress(subsystem)["completed_steps"]

    def get_total_steps(self, subsystem) -> int:
        return self._progress(subsystem)["total_steps"]

    def get_progress_pct(self, subsystem) -> float:
        return self._progress(subsystem)["progress_pct"]

    def get_active_members_count(self, subsystem) -> int:
        if hasattr(subsystem, "annotated_active_members_count"):
            return subsystem.annotated_active_members_count
        return sum(1 for row in subsystem.member_assignments.all() if row.end_date is None)

    def get_children_count(self, subsystem) -> int:
        if hasattr(subsystem, "annotated_children_count"):
            return subsystem.annotated_children_count
        return subsystem.children.count()


class SubsystemDetailSerializer(SubsystemSerializer):
    """Full single-subsystem detail including children, step_progress, active_members, and counts."""

    children = serializers.SerializerMethodField()
    step_progress = serializers.SerializerMethodField()
    active_members = serializers.SerializerMethodField()
    counts = serializers.SerializerMethodField()
    can_manage = serializers.SerializerMethodField()
    can_configure_lifecycle = serializers.SerializerMethodField()

    class Meta(SubsystemSerializer.Meta):
        fields = SubsystemSerializer.Meta.fields + [
            "children",
            "step_progress",
            "active_members",
            "counts",
            "can_manage",
            "can_configure_lifecycle",
        ]
        read_only_fields = fields

    @extend_schema_field(SubsystemChildSummarySerializer(many=True))
    def get_children(self, subsystem):
        return self.context.get("children_data", [])

    @extend_schema_field(SubsystemStepProgressItemSerializer(many=True))
    def get_step_progress(self, subsystem):
        rows = sorted(subsystem.step_progress.all(), key=lambda r: (r.step_order, r.id))
        return [serialize_progress_row(r) for r in rows]

    @extend_schema_field(MemberSubsystemSerializer(many=True))
    def get_active_members(self, subsystem):
        current = [row for row in subsystem.member_assignments.all() if row.end_date is None]
        return MemberSubsystemSerializer(current, many=True).data

    @extend_schema_field(SubsystemCountsSerializer)
    def get_counts(self, subsystem):
        return self.context.get(
            "counts",
            {
                "children_count": subsystem.children.count(),
                "documents_count": 0,
                "parts_count": 0,
                "purchase_requests_count": 0,
                "tasks_count": 0,
                "telemetry_sessions_count": 0,
            },
        )

    def get_can_manage(self, subsystem) -> bool:
        return can_manage_subsystem_dept(self.context["request"].user, subsystem.org_unit_id)

    def get_can_configure_lifecycle(self, subsystem) -> bool:
        return LifecycleService.can_configure_subsystem_lifecycle(
            self.context["request"].user, subsystem
        )


class SubsystemCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    project_id = serializers.IntegerField()
    org_unit_id = serializers.IntegerField()
    code = serializers.SlugField(max_length=100, required=False, allow_null=True, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    parent_subsystem_id = serializers.IntegerField(required=False, allow_null=True)
    status = serializers.ChoiceField(
        choices=SubsystemStatus.choices, required=False, default=SubsystemStatus.PLANNED
    )
    lifecycle_steps = serializers.JSONField(required=False, allow_null=True)


class SubsystemUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, required=False)
    code = serializers.SlugField(max_length=100, required=False, allow_null=True, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    parent_subsystem_id = serializers.IntegerField(required=False, allow_null=True)
    org_unit_id = serializers.IntegerField(required=False)
    status = serializers.ChoiceField(choices=SubsystemStatus.choices, required=False)
    reason = serializers.CharField(required=False, allow_blank=True)


class SubsystemStatusChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=SubsystemStatus.choices)
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class SubsystemStatusChangeResponseSerializer(serializers.Serializer):
    subsystem = SubsystemDetailSerializer()
    history_entry = SubsystemStatusHistorySerializer(allow_null=True)


class SubsystemCloneBlueprintSerializer(serializers.Serializer):
    source_project_id = serializers.IntegerField()
    target_project_id = serializers.IntegerField()
    source_subsystem_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False, allow_null=True
    )
    org_unit_mapping = serializers.DictField(
        child=serializers.IntegerField(), required=False, default=dict
    )
    include_members = serializers.BooleanField(required=False, default=False)
    code_prefix = serializers.SlugField(
        max_length=40, required=False, allow_null=True, allow_blank=True
    )
    lifecycle_steps = serializers.JSONField(required=False, allow_null=True)


class SubsystemCloneBlueprintResponseSerializer(serializers.Serializer):
    cloned_count = serializers.IntegerField()
    subsystems = SubsystemSerializer(many=True)
