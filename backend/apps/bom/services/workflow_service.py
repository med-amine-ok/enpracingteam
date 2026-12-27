"""
Revision lifecycle & approval workflow service for apps.bom.

State machine:
  draft -> in_review           (submit)
  in_review -> approved        (approve; supersedes any prior approved revision of same code)
  in_review -> draft           (request_changes; requires comment)
  approved|superseded -> new draft r{N+1} (create_revision; original stays immutable)
"""
from __future__ import annotations

import logging

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.bom.models import BomApprovalLog, BomDocument, BomStatus
from apps.bom.services.bom_service import BomService
from apps.bom.services.exceptions import BomValidationError
from apps.members.models import MemberRoleType, Membership

logger = logging.getLogger(__name__)


def _approver_recipient_ids(bom: BomDocument, *, exclude_member_id: int | None = None) -> list[int]:
    """Collect project manager + owning technical team admins for review notifications."""
    ids: list[int] = []
    project = bom.project
    if project.project_manager_id:
        ids.append(project.project_manager_id)
    if project.parent_project_id and project.parent_project.project_manager_id:
        ids.append(project.parent_project.project_manager_id)
    if project.org_unit_id:
        team_root = project.org_unit.owning_technical_team() or project.org_unit
        admin_ids = (
            Membership.objects.filter(
                org_unit_id=team_root.id,
                role__role_type=MemberRoleType.ADMIN,
                end_date__isnull=True,
            )
            .exclude(role__code="executive-bureau-member")
            .values_list("member_id", flat=True)
        )
        ids.extend(admin_ids)
    return [mid for mid in ids if mid is not None and mid != exclude_member_id]


def _notify_bom_workflow(event: str, bom: BomDocument, recipient_ids: list[int], *, actor=None) -> None:
    """
    Dispatch BOM workflow alerts through `apps.communication.notify` once Phase 6 BOM
    notification kinds are wired (safe no-op if the hook is not yet installed).
    """
    if not recipient_ids:
        return
    try:
        from apps.communication import notify as comm_notify

        handler = getattr(comm_notify, f"bom_{event}", None)
        if callable(handler):
            handler(bom, recipient_ids, actor=actor)
    except Exception:
        logger.exception("Failed dispatching BOM workflow notification '%s' for BOM #%s", event, bom.pk)


class BomWorkflowService:
    """Transactional workflow transitions with immutable BomApprovalLog & ranking-safe alerts."""

    @classmethod
    @transaction.atomic
    def submit(cls, bom: BomDocument, *, actor, comment: str = "") -> BomDocument:
        bom = (
            BomDocument.objects.select_for_update(of=("self",))
            .select_related("project", "project__parent_project", "project__org_unit")
            .get(pk=bom.pk)
        )

        if bom.status != BomStatus.DRAFT:
            raise BomValidationError(
                f"Only draft BOMs can be submitted for review (current status: '{bom.status}')."
            )

        prev_status = bom.status
        bom.status = BomStatus.IN_REVIEW
        bom.submitted_by = actor
        bom.submitted_at = timezone.now()
        bom.save(update_fields=["status", "submitted_by", "submitted_at", "updated_at"])

        BomApprovalLog.objects.create(
            bom=bom,
            from_status=prev_status,
            to_status=BomStatus.IN_REVIEW,
            actor=actor,
            comment=(comment or "").strip(),
        )

        recipients = _approver_recipient_ids(bom, exclude_member_id=actor.pk)
        _notify_bom_workflow("submitted", bom, recipients, actor=actor)
        return bom

    @classmethod
    @transaction.atomic
    def approve(cls, bom: BomDocument, *, actor, comment: str = "") -> BomDocument:
        bom = BomDocument.objects.select_for_update(of=("self",)).select_related("project").get(pk=bom.pk)

        if bom.status != BomStatus.IN_REVIEW:
            raise BomValidationError(
                f"Only BOMs in 'in_review' status can be approved (current status: '{bom.status}')."
            )
        # SEC-M05 Separation of Duties: submitter cannot self-approve their own BOM (unless Superuser).
        if (
            bom.submitted_by_id is not None
            and actor is not None
            and bom.submitted_by_id == actor.pk
            and not getattr(actor, "is_superuser", False)
        ):
            raise BomValidationError("You cannot approve a BOM revision that you submitted yourself.")

        # Mark any previously approved revision of the same (project, code) as superseded
        prior_approved = list(
            BomDocument.objects.select_for_update()
            .filter(project_id=bom.project_id, code=bom.code, status=BomStatus.APPROVED)
            .exclude(pk=bom.pk)
        )
        for old_bom in prior_approved:
            old_bom.status = BomStatus.SUPERSEDED
            old_bom.save(update_fields=["status", "updated_at"])
            BomApprovalLog.objects.create(
                bom=old_bom,
                from_status=BomStatus.APPROVED,
                to_status=BomStatus.SUPERSEDED,
                actor=actor,
                comment=f"Superseded by revision {bom.revision_label}.",
            )

        prev_status = bom.status
        bom.status = BomStatus.APPROVED
        bom.approved_by = actor
        bom.approved_at = timezone.now()
        bom.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

        BomApprovalLog.objects.create(
            bom=bom,
            from_status=prev_status,
            to_status=BomStatus.APPROVED,
            actor=actor,
            comment=(comment or "").strip(),
        )

        recipients = [
            mid
            for mid in (bom.created_by_id, bom.submitted_by_id)
            if mid is not None and mid != actor.pk
        ]
        _notify_bom_workflow("approved", bom, recipients, actor=actor)
        return bom

    @classmethod
    @transaction.atomic
    def request_changes(cls, bom: BomDocument, *, actor, comment: str) -> BomDocument:
        cleaned_comment = (comment or "").strip()
        if not cleaned_comment:
            raise BomValidationError("A review comment is required when requesting changes.")

        bom = BomDocument.objects.select_for_update(of=("self",)).select_related("project").get(pk=bom.pk)
        if bom.status != BomStatus.IN_REVIEW:
            raise BomValidationError(
                f"Only BOMs in 'in_review' status can be returned for changes (current status: '{bom.status}')."
            )

        prev_status = bom.status
        bom.status = BomStatus.DRAFT
        bom.save(update_fields=["status", "updated_at"])

        BomApprovalLog.objects.create(
            bom=bom,
            from_status=prev_status,
            to_status=BomStatus.DRAFT,
            actor=actor,
            comment=cleaned_comment,
        )

        recipients = [
            mid
            for mid in (bom.created_by_id, bom.submitted_by_id)
            if mid is not None and mid != actor.pk
        ]
        _notify_bom_workflow("changes_requested", bom, recipients, actor=actor)
        return bom

    @classmethod
    @transaction.atomic
    def create_revision(cls, source_bom: BomDocument, *, actor, comment: str = "") -> BomDocument:
        source_bom = (
            BomDocument.objects.select_for_update(of=("self",))
            .select_related("project", "template")
            .get(pk=source_bom.pk)
        )

        if source_bom.status not in (BomStatus.APPROVED, BomStatus.SUPERSEDED):
            raise BomValidationError(
                "A new revision can only be branched from an 'approved' or 'superseded' BOM."
            )

        max_rev = (
            BomDocument.objects.filter(project_id=source_bom.project_id, code=source_bom.code)
            .aggregate(m=Max("revision_number"))["m"]
            or source_bom.revision_number
        )
        new_rev_num = max_rev + 1

        new_bom = BomDocument.objects.create(
            project=source_bom.project,
            template=source_bom.template,
            code=source_bom.code,
            title=source_bom.title,
            revision_number=new_rev_num,
            previous_revision=source_bom,
            status=BomStatus.DRAFT,
            currency=source_bom.currency,
            metadata=dict(source_bom.metadata or {}),
            cover_image=source_bom.cover_image,
            competition_logo=source_bom.competition_logo,
            created_by=actor,
        )
        BomService.clone_tree(source_bom, new_bom, actor=actor)

        BomApprovalLog.objects.create(
            bom=new_bom,
            from_status=None,
            to_status=BomStatus.DRAFT,
            actor=actor,
            comment=(
                (comment or "").strip()
                or f"Created revision {new_bom.revision_label} from {source_bom.revision_label}."
            ),
        )
        return new_bom
