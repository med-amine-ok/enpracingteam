"""DRF views for the 7 Project Creation Wizard endpoints (/api/projects/wizard/*)."""
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projects.api.wizard_serializers import (
    WizardBootstrapResponseSerializer,
    WizardCheckEmailsResponseSerializer,
    WizardCheckEmailsSerializer,
    WizardCommitInputSerializer,
    WizardCommitResponseSerializer,
    WizardConflictResponseSerializer,
    WizardDraftCreateSerializer,
    WizardDraftSerializer,
    WizardStepUpdateResponseSerializer,
    WizardStepUpdateSerializer,
    WizardValidateInputSerializer,
    WizardValidationResponseSerializer,
)
from apps.projects.models import ProjectWizardDraft, WizardDraftStatus
from apps.projects.permissions import CanCreateProjects, IsDraftOwnerOrSuperuser
from apps.projects.serializers import ProjectSerializer
from apps.projects.services import (
    ProjectWizardService,
    WizardConflictError,
    WizardValidationFailedError,
)
from apps.projects.views import annotated_project_queryset


class WizardBootstrapView(APIView):
    """Single-shot catalog load for the Club & Technical Project Creation Wizard."""

    permission_classes = [CanCreateProjects]

    @extend_schema(
        summary="Load wizard bootstrap catalogs and what the viewer may create",
        responses={200: WizardBootstrapResponseSerializer},
    )
    def get(self, request):
        data = ProjectWizardService.get_bootstrap_payload(request.user)
        return Response(data, status=status.HTTP_200_OK)


class WizardDraftListCreateView(generics.ListCreateAPIView):
    """List caller's drafts (superuser sees all) or create a new resumable ProjectWizardDraft."""

    permission_classes = [CanCreateProjects]
    serializer_class = WizardDraftSerializer
    pagination_class = None

    def get_queryset(self):
        qs = ProjectWizardDraft.objects.select_related("created_by", "committed_project")
        if not self.request.user.is_superuser:
            qs = qs.filter(created_by=self.request.user)

        raw_status = (self.request.query_params.get("status") or "").strip().lower()
        if raw_status in WizardDraftStatus.values:
            qs = qs.filter(status=raw_status)
        elif raw_status != "all":
            qs = qs.exclude(status=WizardDraftStatus.DISCARDED)

        return qs.order_by("-updated_at")

    @extend_schema(
        summary="List project wizard drafts",
        parameters=[
            OpenApiParameter(
                "status",
                str,
                description="Filter by in_progress, committed, discarded, or all (default excludes discarded).",
            )
        ],
        responses={200: WizardDraftSerializer(many=True)},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Create a new project wizard draft",
        request=WizardDraftCreateSerializer,
        responses={201: WizardDraftSerializer},
    )
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        inp = WizardDraftCreateSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        v = inp.validated_data
        draft = ProjectWizardService.create_draft(
            actor=request.user,
            workflow_type=v["workflow_type"],
            initial_payload=v.get("payload") or {},
        )
        draft = ProjectWizardDraft.objects.select_related("created_by", "committed_project").get(
            pk=draft.pk
        )
        return Response(WizardDraftSerializer(draft).data, status=status.HTTP_201_CREATED)


class WizardDraftDetailView(APIView):
    """Retrieve full draft state for resume or soft-discard an uncommitted draft."""

    permission_classes = [IsDraftOwnerOrSuperuser]

    def _get_draft(self, request, draft_id):
        draft = get_object_or_404(
            ProjectWizardDraft.objects.select_related("created_by", "committed_project"),
            pk=draft_id,
        )
        self.check_object_permissions(request, draft)
        return draft

    @extend_schema(
        summary="Retrieve a project wizard draft",
        responses={200: WizardDraftSerializer},
    )
    def get(self, request, draft_id):
        draft = self._get_draft(request, draft_id)
        return Response(WizardDraftSerializer(draft).data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Soft-discard an uncommitted project wizard draft",
        responses={204: None},
    )
    def delete(self, request, draft_id):
        draft = self._get_draft(request, draft_id)
        ProjectWizardService.discard_draft(request.user, draft)
        return Response(status=status.HTTP_204_NO_CONTENT)


class WizardDraftStepUpdateView(APIView):
    """Save one wizard step with optimistic locking (`version`). Returns 409 on stale version."""

    permission_classes = [IsDraftOwnerOrSuperuser]

    @extend_schema(
        summary="Save a wizard step with optimistic version locking",
        request=WizardStepUpdateSerializer,
        responses={
            200: WizardStepUpdateResponseSerializer,
            409: WizardConflictResponseSerializer,
        },
    )
    def patch(self, request, draft_id, step_key):
        draft = get_object_or_404(ProjectWizardDraft, pk=draft_id)
        self.check_object_permissions(request, draft)

        inp = WizardStepUpdateSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        v = inp.validated_data

        try:
            updated_draft, step_errors, step_warnings = ProjectWizardService.save_step(
                actor=request.user,
                draft_id=draft.pk,
                step_key=step_key,
                expected_version=v["version"],
                data=v["data"],
            )
        except WizardConflictError as exc:
            return Response(
                {
                    "detail": exc.detail,
                    "current_version": exc.current_version,
                },
                status=status.HTTP_409_CONFLICT,
            )

        updated_draft = ProjectWizardDraft.objects.select_related(
            "created_by", "committed_project"
        ).get(pk=updated_draft.pk)
        return Response(
            {
                "draft": WizardDraftSerializer(updated_draft).data,
                "step_errors": step_errors,
                "step_warnings": step_warnings,
            },
            status=status.HTTP_200_OK,
        )


class WizardDraftCheckEmailsView(APIView):
    """Batch-check candidate invite emails against existing Members."""

    permission_classes = [IsDraftOwnerOrSuperuser]

    @extend_schema(
        summary="Batch-check candidate invite emails against existing members",
        request=WizardCheckEmailsSerializer,
        responses={200: WizardCheckEmailsResponseSerializer},
    )
    def post(self, request, draft_id):
        draft = get_object_or_404(ProjectWizardDraft, pk=draft_id)
        self.check_object_permissions(request, draft)

        inp = WizardCheckEmailsSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        emails = inp.validated_data.get("emails", None)
        result = ProjectWizardService.check_draft_emails(draft, emails=emails)
        return Response(result, status=status.HTTP_200_OK)


class WizardDraftValidateView(APIView):
    """Read-only cross-step dry-run validation returning errors by step, warnings, and summary."""

    permission_classes = [IsDraftOwnerOrSuperuser]

    @extend_schema(
        summary="Run read-only dry-run validation on a project wizard draft",
        request=WizardValidateInputSerializer,
        responses={200: WizardValidationResponseSerializer},
    )
    def post(self, request, draft_id):
        draft = get_object_or_404(ProjectWizardDraft, pk=draft_id)
        self.check_object_permissions(request, draft)
        inp = WizardValidateInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        result = ProjectWizardService.validate_draft(
            request.user, draft, target_status=inp.validated_data.get("target_status")
        )
        return Response(result, status=status.HTTP_200_OK)


class WizardDraftCommitView(APIView):
    """Atomically commit a validated wizard draft (supports Idempotency-Key header)."""

    permission_classes = [IsDraftOwnerOrSuperuser]

    @extend_schema(
        summary="Atomically commit a project wizard draft",
        parameters=[
            OpenApiParameter(
                name="Idempotency-Key",
                type=str,
                location=OpenApiParameter.HEADER,
                required=False,
                description="Optional idempotency key for safe retries (returns 200 on replay, 409 on mismatch).",
            )
        ],
        request=WizardCommitInputSerializer,
        responses={
            201: WizardCommitResponseSerializer,
            200: WizardCommitResponseSerializer,
            400: WizardValidationResponseSerializer,
            409: WizardConflictResponseSerializer,
        },
    )
    def post(self, request, draft_id):
        draft = get_object_or_404(ProjectWizardDraft, pk=draft_id)
        self.check_object_permissions(request, draft)

        inp = WizardCommitInputSerializer(data=request.data)
        inp.is_valid(raise_exception=True)
        v = inp.validated_data
        idem_key = request.headers.get("Idempotency-Key") or request.META.get(
            "HTTP_IDEMPOTENCY_KEY"
        )

        try:
            project, summary, created_now = ProjectWizardService.commit(
                actor=request.user,
                draft_id=draft.pk,
                target_status=v["target_status"],
                send_invitation_emails=v["send_invitation_emails"],
                idempotency_key=idem_key,
            )
        except WizardValidationFailedError as exc:
            return Response(exc.validation_result, status=status.HTTP_400_BAD_REQUEST)
        except WizardConflictError as exc:
            return Response(
                {
                    "detail": exc.detail,
                    "current_version": exc.current_version,
                },
                status=status.HTTP_409_CONFLICT,
            )

        hydrated = annotated_project_queryset().get(pk=project.pk)
        project_data = ProjectSerializer(hydrated, context={"request": request}).data
        return Response(
            {
                "idempotent_replay": not created_now,
                "project": project_data,
                "summary": summary,
            },
            status=status.HTTP_201_CREATED if created_now else status.HTTP_200_OK,
        )
