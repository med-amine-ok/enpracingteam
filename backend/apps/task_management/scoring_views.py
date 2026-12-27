"""The confidential scoring API, under /api/scoring/ (guide §13–14, plan §3.3, policy D-3).

Security & 3-Tier Ranking RBAC (Policy D-3):
  - `IsScoringAdmin`: superuser or active `ranking-admin` role / `Ranking Admins` group.
  - `IsScoringConfigAdmin`: superuser or active `ranking-config-admin` role / `Ranking Config Admins` group.
  - `IsScoringPublishAdmin`: superuser or active `ranking-publish-admin` role / `Ranking Publish Admins` group.
  - `IsQualityInputAuthorized`: `IsScoringAdmin` (all departments) OR active Department Head strictly for
    their own headed department(s).
  - Whoever lacks access receives HTTP 404 NotFound (never 401/403) so confidential endpoints do not appear to exist.
"""

from decimal import Decimal

from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.members.models import OrgUnit
from apps.members.serializers import MemberSummarySerializer

from .access import access_for, hidden
from .models import (
    CalculationRun, Deliverable, DeliverableStatus, FormulaVersion, QualityDataStatus, RankingAuditLog,
    ReviewDecision, RevisionSeverity, ScoreSnapshot, Season, TimeInput,
)
from .services import scoring
from .services.common import refuse
from .services.submissions import set_quality


class ScoringAdmin(BasePermission):
    def has_permission(self, request, view):
        if not access_for(request).is_scoring_admin:
            raise hidden()
        return True


class ScoringConfigOrAdmin(BasePermission):
    def has_permission(self, request, view):
        access = access_for(request)
        if not (access.is_scoring_admin or access.is_scoring_config_admin):
            raise hidden()
        return True


class ScoringPublishOrAdmin(BasePermission):
    def has_permission(self, request, view):
        access = access_for(request)
        if not (access.is_scoring_admin or access.is_scoring_publish_admin):
            raise hidden()
        return True


class IsQualityInputAuthorized(BasePermission):
    """D-3: Ranking Admins (all departments) or active Department Heads (strictly own headed departments)."""

    def has_permission(self, request, view):
        if not access_for(request).can_access_quality_inputs:
            raise hidden()
        return True


# --- Serializers (scoring data: never used by the operational API; zero OpenApiTypes.OBJECT) ---


class FormulaVersionSerializer(serializers.ModelSerializer):
    created_by = MemberSummarySerializer(read_only=True, allow_null=True)
    reason = serializers.CharField(write_only=True)

    class Meta:
        model = FormulaVersion
        exclude = []
        read_only_fields = ["created_at", "created_by"]

    def validate(self, attrs):
        weights = sum(attrs.get(name, Decimal("0")) for name in (
            "weight_effort", "weight_complexity", "weight_uncertainty", "weight_responsibility"))
        if weights != Decimal("1"):
            raise serializers.ValidationError({"weight_effort": ["The four rubric weights must total 1."]})
        return attrs


class RunIssueSerializer(serializers.Serializer):
    deliverable = serializers.IntegerField(required=False)
    code = serializers.CharField(required=False, allow_blank=True)
    title = serializers.CharField(required=False, allow_blank=True)
    level = serializers.ChoiceField(choices=["error", "warning", "info"])
    message = serializers.CharField()


class RunSerializer(serializers.ModelSerializer):
    formula_version = serializers.SlugRelatedField(slug_field="code", read_only=True)
    triggered_by = MemberSummarySerializer(read_only=True, allow_null=True)
    published_by = MemberSummarySerializer(read_only=True, allow_null=True)
    season_label = serializers.CharField(source="season.label", read_only=True)
    issues = RunIssueSerializer(many=True, read_only=True)

    class Meta:
        model = CalculationRun
        fields = [
            "id", "season", "season_label", "formula_version", "triggered_by", "triggered_at", "completed_at",
            "status", "records_processed", "warnings_count", "errors_count", "issues", "notes", "is_published",
            "published_at", "published_by",
        ]


class RunCreateSerializer(serializers.Serializer):
    season = serializers.IntegerField()
    formula_version = serializers.IntegerField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class ScoringReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class ScoreWorkOrderBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    title = serializers.CharField()


class ScoreDeliverableBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    title = serializers.CharField()
    work_order = ScoreWorkOrderBriefSerializer()


class RevisionRoundOutSerializer(serializers.Serializer):
    round = serializers.IntegerField()
    attributable_index = serializers.IntegerField(allow_null=True, required=False)
    severity = serializers.CharField()
    attributable = serializers.BooleanField()
    escalation = serializers.CharField()
    penalty = serializers.CharField()


class ScoreSnapshotSerializer(serializers.ModelSerializer):
    member = MemberSummarySerializer(read_only=True)
    deliverable = serializers.SerializerMethodField()
    formula_version = serializers.SlugRelatedField(slug_field="code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    revision_rounds = RevisionRoundOutSerializer(many=True, read_only=True)

    class Meta:
        model = ScoreSnapshot
        fields = [
            "id", "member", "deliverable", "department", "department_name", "formula_version", "calculation_run",
            "budget_tier", "weight", "allocated_points", "raw_quality", "quality_factor", "time_factor",
            "revision_penalty", "revision_rounds", "delay_ratio", "effective_deadline", "first_submission_at",
            "member_count", "earned_points", "is_superseded", "superseded_by", "superseded_reason", "created_at",
        ]

    def get_deliverable(self, snapshot) -> ScoreDeliverableBriefSerializer:
        deliverable = snapshot.deliverable
        return {
            "id": deliverable.pk,
            "code": deliverable.code,
            "title": deliverable.title,
            "work_order": {
                "id": deliverable.work_order_id,
                "code": deliverable.work_order.code,
                "title": deliverable.work_order.title,
            },
        }


class TimeInputSerializer(serializers.ModelSerializer):
    deliverable_code = serializers.CharField(source="deliverable.code", read_only=True, allow_null=True)
    deliverable_title = serializers.CharField(source="deliverable.title", read_only=True)
    work_order_id = serializers.IntegerField(source="deliverable.work_order_id", read_only=True)
    department_id = serializers.IntegerField(source="deliverable.work_order.department_id", read_only=True)
    department_name = serializers.CharField(source="deliverable.work_order.department.name", read_only=True)
    formula_version = serializers.SlugRelatedField(slug_field="code", read_only=True, allow_null=True)

    class Meta:
        model = TimeInput
        fields = [
            "id", "deliverable", "deliverable_code", "deliverable_title", "work_order_id", "department_id",
            "department_name", "snapshot", "start_date", "original_deadline", "effective_deadline",
            "first_submission_at", "total_relief_days", "delay_ratio", "time_factor", "formula_version",
            "calculated_at",
        ]


class AuditSerializer(serializers.ModelSerializer):
    actor = MemberSummarySerializer(read_only=True, allow_null=True)

    class Meta:
        model = RankingAuditLog
        fields = ["id", "action", "entity_type", "entity_id", "actor", "old_value", "new_value", "reason", "occurred_at"]


class QualityWriteSerializer(serializers.Serializer):
    raw_quality = serializers.DecimalField(max_digits=3, decimal_places=1, min_value=0, max_value=5, allow_null=True,
                                           required=False)
    data_status = serializers.ChoiceField(choices=QualityDataStatus.choices)
    note = serializers.CharField(required=False, allow_blank=True, default="")
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class QualityRoundOutSerializer(serializers.Serializer):
    number = serializers.IntegerField()
    complete = serializers.BooleanField()
    submitted_at = serializers.DateTimeField(allow_null=True)
    decision = serializers.ChoiceField(choices=ReviewDecision.choices, allow_null=True)
    severity = serializers.ChoiceField(choices=RevisionSeverity.choices, allow_null=True)
    attributable = serializers.BooleanField(allow_null=True)


class QualityDeliverableOutSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    title = serializers.CharField()
    status = serializers.ChoiceField(choices=DeliverableStatus.choices)
    acceptance_criteria = serializers.CharField()


class QualityDeptBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class QualityInputRowSerializer(serializers.Serializer):
    deliverable = QualityDeliverableOutSerializer()
    work_order = ScoreWorkOrderBriefSerializer()
    department = QualityDeptBriefSerializer()
    season = serializers.IntegerField()
    members = MemberSummarySerializer(many=True)
    first_complete_submission_at = serializers.DateTimeField(allow_null=True)
    rounds = QualityRoundOutSerializer(many=True)
    raw_quality = serializers.CharField(allow_null=True)
    data_status = serializers.ChoiceField(choices=QualityDataStatus.choices)
    note = serializers.CharField()
    last_modified_at = serializers.DateTimeField(allow_null=True)
    entered_by = MemberSummarySerializer(allow_null=True)


class MemberRankingRowSerializer(serializers.Serializer):
    member_id = serializers.IntegerField()
    name = serializers.CharField()
    total = serializers.CharField()
    deliverables = serializers.IntegerField()
    rank = serializers.IntegerField()


class DepartmentRankingRowSerializer(serializers.Serializer):
    department_id = serializers.IntegerField(allow_null=True)
    name = serializers.CharField()
    total = serializers.CharField()
    member_count = serializers.IntegerField()
    rank = serializers.IntegerField()


class RunRankingsSerializer(serializers.Serializer):
    run = RunSerializer()
    members = MemberRankingRowSerializer(many=True)
    departments = DepartmentRankingRowSerializer(many=True)


class MemberScoresSerializer(serializers.Serializer):
    member_id = serializers.IntegerField()
    total = serializers.CharField()
    scores = ScoreSnapshotSerializer(many=True)
    earlier = ScoreSnapshotSerializer(many=True)


class ValidationIssueSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(
        choices=["quality_missing", "quality_correction", "quality_unconfirmed", "weights", "no_cutoff"]
    )
    deliverable = serializers.IntegerField(required=False)
    work_order = serializers.IntegerField(required=False)
    season = serializers.IntegerField(required=False)
    code = serializers.CharField(allow_null=True, required=False)
    title = serializers.CharField(required=False)
    department = serializers.CharField(required=False)
    total = serializers.CharField(required=False)


class ScoringDashboardSeasonSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    label = serializers.CharField()
    scoring_cutoff_at = serializers.DateTimeField(allow_null=True)


class ScoringDashboardSerializer(serializers.Serializer):
    season = ScoringDashboardSeasonSerializer()
    deliverables = serializers.IntegerField()
    validated = serializers.IntegerField()
    quality_complete = serializers.IntegerField()
    departments = serializers.IntegerField()
    members = serializers.IntegerField()
    issues = ValidationIssueSerializer(many=True)
    latest_run = RunSerializer(allow_null=True)
    published_run = RunSerializer(allow_null=True)
    current_formula = serializers.CharField(allow_null=True)
    recent = AuditSerializer(many=True)


class DepartmentRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField()
    name = serializers.CharField()


class DepartmentScoringDashboardSerializer(serializers.Serializer):
    department = DepartmentRefSerializer()
    season_id = serializers.IntegerField(allow_null=True)
    total_points = serializers.CharField()
    deliverables_scored = serializers.IntegerField()
    member_count = serializers.IntegerField()
    members = MemberRankingRowSerializer(many=True)


def season_of(request):
    value = request.query_params.get("season")
    if value:
        return get_object_or_404(Season, pk=value) if str(value).isdigit() else refuse("A season id is expected.")
    season = Season.objects.filter(is_active=True).first()
    if season is None:
        refuse("No current season.")
    return season


# --- Quality inputs (D-3: Ranking Admins for all depts; active Department Heads strictly own dept) ---


class QualityInputViewSet(viewsets.GenericViewSet):
    """The quality marks of the submitted and validated Deliverables (Ranking Admins + own-dept Heads)."""

    permission_classes = [IsQualityInputAuthorized]
    pagination_class = None
    queryset = Deliverable.objects.all()
    serializer_class = QualityWriteSerializer

    def scope(self, request):
        access = access_for(request)
        queryset = Deliverable.objects.filter(
            status__in=(DeliverableStatus.VALIDATED, DeliverableStatus.SUBMITTED, DeliverableStatus.REVISION_REQUESTED)
        ).select_related(
            "work_order__department", "work_order__season", "first_complete", "quality_input__entered_by"
        ).prefetch_related(
            "assignments__member", "submissions__review__revision"
        )
        if not access.is_scoring_admin:
            # Option B: Team Leads (4A) & Assigned Team Managers (4B) see ONLY their own technical team's departments.
            queryset = queryset.filter(work_order__department_id__in=access.ranking_team_unit_ids)
        return queryset

    def row(self, deliverable):
        quality = getattr(deliverable, "quality_input", None)
        rounds = [
            {"number": item.submission_number, "complete": item.is_complete, "submitted_at": item.submitted_at,
             "decision": item.review.decision if hasattr(item, "review") else None,
             "severity": item.review.revision.severity if hasattr(item, "review") and hasattr(item.review, "revision") else None,
             "attributable": item.review.revision.is_attributable
             if hasattr(item, "review") and hasattr(item.review, "revision") else None}
            for item in deliverable.submissions.all()
        ]
        first = getattr(deliverable, "first_complete", None)
        return {
            "deliverable": {"id": deliverable.pk, "code": deliverable.code, "title": deliverable.title,
                            "status": deliverable.status, "acceptance_criteria": deliverable.acceptance_criteria},
            "work_order": {"id": deliverable.work_order_id, "code": deliverable.work_order.code,
                           "title": deliverable.work_order.title},
            "department": {"id": deliverable.work_order.department_id, "name": deliverable.work_order.department.name},
            "season": deliverable.work_order.season_id,
            "members": MemberSummarySerializer(
                [a.member for a in deliverable.assignments.all() if a.is_active], many=True
            ).data,
            "first_complete_submission_at": first.first_submitted_at if first else None,
            "rounds": rounds,
            "raw_quality": str(quality.raw_quality) if quality and quality.raw_quality is not None else None,
            "data_status": quality.data_status if quality else QualityDataStatus.INCOMPLETE,
            "note": quality.note if quality else "",
            "last_modified_at": quality.last_modified_at if quality else None,
            "entered_by": MemberSummarySerializer(quality.entered_by).data if quality and quality.entered_by else None,
        }

    @extend_schema(
        parameters=[
            OpenApiParameter("season", int, description="Filter by season id."),
            OpenApiParameter("department", int, description="Filter by department id."),
            OpenApiParameter("data_status", str, description="Comma-separated quality data statuses."),
        ],
        responses=QualityInputRowSerializer(many=True),
        summary="Quality inputs to enter or confirm (Ranking Admins: all depts; Department Heads: own dept only)",
    )
    def list(self, request):
        queryset = self.scope(request)
        season = request.query_params.get("season")
        if season and season.isdigit():
            queryset = queryset.filter(work_order__season_id=season)
        department = request.query_params.get("department")
        if department and department.isdigit():
            queryset = queryset.filter(work_order__department_id=department)
        rows = [self.row(item) for item in queryset.order_by("work_order__department__name", "code")]
        wanted = request.query_params.get("data_status")
        if wanted:
            rows = [row for row in rows if row["data_status"] in wanted.split(",")]
        return Response(rows)

    @extend_schema(
        request=QualityWriteSerializer,
        responses=QualityInputRowSerializer,
        summary="Save, confirm or flag a quality input (404 for unauthorized departments)",
    )
    def update(self, request, pk=None):
        deliverable = get_object_or_404(self.scope(request), pk=pk)
        serializer = QualityWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if deliverable.status != DeliverableStatus.VALIDATED:
            refuse("The quality mark is entered once the Deliverable is validated.")
        set_quality(request.user, deliverable, data.get("raw_quality"), data["data_status"], data["note"], data["reason"])
        deliverable = self.scope(request).get(pk=deliverable.pk)
        return Response(self.row(deliverable))

    @extend_schema(responses=AuditSerializer(many=True), summary="The changes of a quality input")
    @action(detail=True)
    def history(self, request, pk=None):
        deliverable = get_object_or_404(self.scope(request), pk=pk)
        rows = RankingAuditLog.objects.filter(
            entity_type="deliverable", entity_id=deliverable.pk, action="quality_input_changed"
        ).select_related("actor")
        return Response(AuditSerializer(rows, many=True).data)


# --- Time Inputs (read-only computed time factors) ---


class TimeInputViewSet(viewsets.GenericViewSet):
    """Strictly read-only computed TimeInput rows (`IsScoringAdmin`; 404 to all others)."""

    permission_classes = [ScoringAdmin]
    pagination_class = None
    queryset = TimeInput.objects.all()
    serializer_class = TimeInputSerializer

    def _base_qs(self):
        return TimeInput.objects.select_related(
            "deliverable__work_order__department", "formula_version"
        ).order_by("-calculated_at", "id")

    @extend_schema(
        parameters=[
            OpenApiParameter("season", int, description="Filter by season id."),
            OpenApiParameter("department", int, description="Filter by department id."),
            OpenApiParameter("deliverable", int, description="Filter by deliverable id."),
        ],
        responses=TimeInputSerializer(many=True),
        summary="Read-only computed time-factor inputs (Ranking Admins only)",
    )
    def list(self, request):
        qs = self._base_qs()
        if (val := request.query_params.get("season")) and val.isdigit():
            qs = qs.filter(deliverable__work_order__season_id=val)
        if (val := request.query_params.get("department")) and val.isdigit():
            qs = qs.filter(deliverable__work_order__department_id=val)
        if (val := request.query_params.get("deliverable")) and val.isdigit():
            qs = qs.filter(deliverable_id=val)
        return Response(TimeInputSerializer(qs[:500], many=True).data)

    @extend_schema(
        parameters=[OpenApiParameter("id", int, OpenApiParameter.PATH, description="Deliverable ID.")],
        responses=TimeInputSerializer,
        summary="Read-only computed TimeInput for one Deliverable (Ranking Admins only)",
    )
    def retrieve(self, request, pk=None):
        ti = get_object_or_404(self._base_qs(), deliverable_id=pk)
        return Response(TimeInputSerializer(ti).data)


# --- Formula versions & Scoring Configuration ---


class FormulaVersionViewSet(viewsets.GenericViewSet):
    permission_classes = [ScoringConfigOrAdmin]
    pagination_class = None
    queryset = FormulaVersion.objects.all()
    serializer_class = FormulaVersionSerializer

    @extend_schema(responses=FormulaVersionSerializer(many=True))
    def list(self, request):
        return Response(FormulaVersionSerializer(FormulaVersion.objects.select_related("created_by"), many=True).data)

    @extend_schema(request=FormulaVersionSerializer, responses=FormulaVersionSerializer, summary="A new formula version (configuration admins)")
    def create(self, request):
        if not access_for(request).is_scoring_config_admin:
            raise hidden()
        serializer = FormulaVersionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        reason = data.pop("reason")
        formula = scoring.new_formula(request.user, data, reason)
        return Response(FormulaVersionSerializer(formula).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=ScoringReasonSerializer,
        responses=FormulaVersionSerializer,
        summary="Make this version the current one (configuration admins)",
    )
    @action(detail=True, methods=["post"], url_path="set-current")
    def set_current(self, request, pk=None):
        if not access_for(request).is_scoring_config_admin:
            raise hidden()
        formula = get_object_or_404(FormulaVersion, pk=pk)
        reason = (request.data.get("reason") or "").strip() or refuse("Give the reason.", "reason")
        return Response(FormulaVersionSerializer(scoring.set_current(request.user, formula, reason)).data)


class ScoringConfigView(APIView):
    """GET /api/scoring/scoring-config/ — active FormulaVersion configuration."""

    permission_classes = [ScoringConfigOrAdmin]

    @extend_schema(responses=FormulaVersionSerializer, summary="Active FCSS formula configuration")
    def get(self, request):
        fv = FormulaVersion.objects.select_related("created_by").filter(is_current=True).first()
        if fv is None:
            raise hidden()
        return Response(FormulaVersionSerializer(fv).data)


# --- Calculation runs ---


class RunViewSet(viewsets.GenericViewSet):
    permission_classes = [ScoringPublishOrAdmin]
    pagination_class = None
    queryset = CalculationRun.objects.all()
    serializer_class = RunSerializer

    @extend_schema(
        parameters=[OpenApiParameter("season", int, description="Filter by season id.")],
        responses=RunSerializer(many=True),
    )
    def list(self, request):
        runs = CalculationRun.objects.select_related("formula_version", "triggered_by", "published_by", "season")
        season = request.query_params.get("season")
        if season and season.isdigit():
            runs = runs.filter(season_id=season)
        return Response(RunSerializer(runs[:100], many=True).data)

    @extend_schema(responses=RunSerializer)
    def retrieve(self, request, pk=None):
        run = get_object_or_404(
            CalculationRun.objects.select_related("formula_version", "triggered_by", "published_by", "season"), pk=pk
        )
        return Response(RunSerializer(run).data)

    @extend_schema(request=RunCreateSerializer, responses=RunSerializer, summary="Run a calculation for a season (publication admins)")
    def create(self, request):
        if not access_for(request).is_scoring_publish_admin:
            raise hidden()
        serializer = RunCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        season = get_object_or_404(Season, pk=data["season"])
        formula = get_object_or_404(FormulaVersion, pk=data["formula_version"]) if data.get("formula_version") else None
        run = scoring.run(request.user, season, formula, data.get("notes", ""))
        return Response(RunSerializer(run).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=ScoringReasonSerializer, responses=RunSerializer, summary="Publish (finalise) a completed calculation (publication admins)")
    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        if not access_for(request).is_scoring_publish_admin:
            raise hidden()
        run = get_object_or_404(CalculationRun, pk=pk)
        return Response(RunSerializer(scoring.publish(request.user, run, request.data.get("reason", ""))).data)

    @extend_schema(
        responses=inline_serializer(
            "FormulaOption",
            fields={"id": serializers.IntegerField(), "code": serializers.CharField(), "is_current": serializers.BooleanField()},
            many=True,
        ),
        summary="Minimal formula version options for starting a calculation run (Publish & Ranking Admins)",
    )
    @action(detail=False, url_path="formula-options")
    def formula_options(self, request):
        rows = FormulaVersion.objects.order_by("-is_current", "-id").values("id", "code", "is_current")
        return Response(list(rows))

    @extend_schema(
        parameters=[OpenApiParameter("department", int, description="Filter leaderboard by department id.")],
        responses=RunRankingsSerializer,
        summary="Members' and departments' rankings in this run (Ranking Admins only — SEC-M07)",
    )
    @action(detail=True)
    def rankings(self, request, pk=None):
        # SEC-M07: Enforce 3-tier SoD — pure Ranking Publish Admins cannot inspect member leaderboards.
        if not access_for(request).is_scoring_admin:
            raise hidden()
        run = get_object_or_404(CalculationRun, pk=pk)
        department = request.query_params.get("department")
        members, departments = scoring.run_rankings(run, int(department) if department and department.isdigit() else None)
        for row in members + departments:
            row["total"] = str(row["total"])
        return Response({"run": RunSerializer(run).data, "members": members, "departments": departments})


# --- Score Snapshots ---


class ScoreViewSet(viewsets.GenericViewSet):
    permission_classes = [ScoringAdmin]
    pagination_class = None
    queryset = ScoreSnapshot.objects.all()
    serializer_class = ScoreSnapshotSerializer

    def snapshots(self):
        return ScoreSnapshot.objects.select_related(
            "member", "deliverable__work_order", "department", "formula_version"
        )

    @extend_schema(
        parameters=[
            OpenApiParameter("calculation_run", int),
            OpenApiParameter("member", int),
            OpenApiParameter("deliverable", int),
            OpenApiParameter("department", int),
            OpenApiParameter("current", str),
        ],
        responses=ScoreSnapshotSerializer(many=True),
        summary="Score snapshots (run, member, deliverable, department, current=1)",
    )
    def list(self, request):
        queryset = self.snapshots()
        for name in ("calculation_run", "member", "deliverable", "department"):
            value = request.query_params.get(name)
            if value and value.isdigit():
                queryset = queryset.filter(**{f"{name}_id": value})
        if request.query_params.get("current"):
            queryset = queryset.filter(is_superseded=False)
        return Response(ScoreSnapshotSerializer(queryset[:500], many=True).data)

    @extend_schema(responses=ScoreSnapshotSerializer)
    def retrieve(self, request, pk=None):
        return Response(ScoreSnapshotSerializer(get_object_or_404(self.snapshots(), pk=pk)).data)

    @extend_schema(
        parameters=[
            OpenApiParameter("member_id", int, OpenApiParameter.PATH),
            OpenApiParameter("run", int, description="Optional calculation run id."),
        ],
        responses=MemberScoresSerializer,
        summary="A member's score in a run, traced to every Deliverable (guide §14.2)",
    )
    @action(detail=False, url_path=r"member/(?P<member_id>\d+)")
    def member(self, request, member_id=None):
        run_id = request.query_params.get("run")
        queryset = self.snapshots().filter(member_id=member_id)
        if run_id and run_id.isdigit():
            queryset = queryset.filter(calculation_run_id=run_id)
        else:
            queryset = queryset.filter(is_superseded=False)
        rows = ScoreSnapshotSerializer(queryset, many=True).data
        total = sum((Decimal(row["earned_points"]) for row in rows), Decimal("0"))
        history = ScoreSnapshot.objects.filter(member_id=member_id).exclude(pk__in=[row["id"] for row in rows])
        return Response({
            "member_id": int(member_id),
            "total": str(total),
            "scores": rows,
            "earlier": ScoreSnapshotSerializer(
                history.select_related("member", "deliverable__work_order", "department", "formula_version")[:200],
                many=True,
            ).data,
        })


# --- Scoring Dashboards & Audit ---


class ScoringDashboardView(APIView):
    permission_classes = [ScoringAdmin]

    @extend_schema(
        parameters=[OpenApiParameter("season", int, description="Optional season id.")],
        responses=ScoringDashboardSerializer,
        operation_id="scoring_dashboard",
        summary="The scoring process for a season: completeness, latest run, publication",
    )
    def get(self, request):
        season = season_of(request)
        issues = scoring.validation_issues(season)
        deliverables = scoring.season_deliverables(season)
        latest = CalculationRun.objects.filter(season=season).select_related(
            "formula_version", "triggered_by", "published_by", "season"
        ).first()
        published = CalculationRun.objects.filter(season=season, is_published=True).select_related(
            "formula_version", "triggered_by", "published_by", "season"
        ).first()
        validated = deliverables.filter(status=DeliverableStatus.VALIDATED).count()
        complete = deliverables.filter(
            status=DeliverableStatus.VALIDATED,
            quality_input__data_status__in=(QualityDataStatus.COMPLETE, QualityDataStatus.SUBMITTED),
        ).count()
        return Response({
            "season": {"id": season.pk, "label": season.label, "scoring_cutoff_at": season.scoring_cutoff_at},
            "deliverables": deliverables.count(),
            "validated": validated,
            "quality_complete": complete,
            "departments": deliverables.values("work_order__department").distinct().count(),
            "members": ScoreSnapshot.objects.filter(calculation_run=latest).values("member").distinct().count()
            if latest else 0,
            "issues": issues,
            "latest_run": RunSerializer(latest).data if latest else None,
            "published_run": RunSerializer(published).data if published else None,
            "current_formula": FormulaVersion.objects.filter(is_current=True).values_list("code", flat=True).first(),
            "recent": AuditSerializer(RankingAuditLog.objects.select_related("actor")[:10], many=True).data,
        })


class ScoringValidationView(APIView):
    permission_classes = [ScoringAdmin]

    @extend_schema(
        parameters=[OpenApiParameter("season", int, description="Optional season id.")],
        responses=ValidationIssueSerializer(many=True),
        operation_id="scoring_dashboard_validation_list",
        summary="Missing or inconsistent scoring inputs for a season (guide screen 29)",
    )
    def get(self, request):
        return Response(scoring.validation_issues(season_of(request)))


class DepartmentScoringDashboardView(APIView):
    """GET /api/scoring/dashboards/department/<id>/ — department leaderboard (Ranking Admins only)."""

    permission_classes = [ScoringAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter("department_id", int, OpenApiParameter.PATH),
            OpenApiParameter("season", int, description="Optional season id."),
        ],
        responses=DepartmentScoringDashboardSerializer,
        summary="Department FCSS leaderboard and totals (Ranking Admins only)",
    )
    def get(self, request, department_id: int):
        dept = get_object_or_404(OrgUnit, pk=department_id)
        season = None
        season_param = request.query_params.get("season")
        if season_param and season_param.isdigit():
            season = get_object_or_404(Season, pk=season_param)
        return Response(scoring.department_ranking_dashboard(dept, season=season))


class AuditViewSet(viewsets.GenericViewSet):
    permission_classes = [ScoringAdmin]
    pagination_class = None
    queryset = RankingAuditLog.objects.all()
    serializer_class = AuditSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("action", str),
            OpenApiParameter("entity_type", str),
            OpenApiParameter("entity_id", int),
            OpenApiParameter("actor", int),
            OpenApiParameter("search", str),
        ],
        responses=AuditSerializer(many=True),
        summary="The scoring audit log (action, entity_type, entity_id, actor filters)",
    )
    def list(self, request):
        rows = RankingAuditLog.objects.select_related("actor")
        params_ = request.query_params
        for name in ("action", "entity_type"):
            if params_.get(name):
                rows = rows.filter(**{name: params_[name]})
        for name in ("entity_id", "actor"):
            value = params_.get(name)
            if value and value.isdigit():
                rows = rows.filter(**{f"{name}_id" if name == "actor" else name: value})
        if params_.get("search"):
            rows = rows.filter(Q(reason__icontains=params_["search"]) | Q(action__icontains=params_["search"]))
        return Response(AuditSerializer(rows[:300], many=True).data)
