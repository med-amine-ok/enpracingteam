"""
Scheduled alert processor for due-soon deliverable reminders (J-3, J-1) and overdue warnings.

Timezone-aware using `settings.NOTIFICATION_TIMEZONE` (default: Africa/Algiers).
Deduplicates in-app notifications separately from e-mail delivery (`NotificationLog`), so
retrying after a temporary SMTP/Brevo outage re-sends the e-mail without ever duplicating
the in-app `Notification`.
"""
from __future__ import annotations

from datetime import date
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Prefetch, Q
from django.utils import timezone

from apps.communication.emails import wants_email
from apps.communication.models import (
    Notification,
    NotificationKind as Kind,
    NotificationLog,
    NotificationLogStatus,
)
from apps.communication.notify import enqueue_email_for_notification, notify
from apps.members.models import MemberRoleType, Membership
from apps.task_management.models import (
    Assignment,
    Deliverable,
    DeliverableStatus,
    ProposalStatus,
    WorkOrderStatus,
)


def _today_in_notification_tz() -> date:
    tz_name = getattr(settings, "NOTIFICATION_TIMEZONE", "Africa/Algiers")
    return timezone.now().astimezone(ZoneInfo(tz_name)).date()


def _active_dept_head_ids(department_id: int | None) -> list[int]:
    if not department_id:
        return []
    return list(
        Membership.objects.filter(
            org_unit_id=department_id,
            role__role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
            end_date__isnull=True,
            member__is_active=True,
        )
        .values_list("member_id", flat=True)
        .distinct()
    )


def _late_warning_count(deliverable_id: int, member) -> int:
    """Highest count of already-delivered warnings (SENT e-mail logs vs distinct in-app warnings)."""
    sent_emails = NotificationLog.objects.filter(
        event_type=Kind.DELIVERABLE_LATE,
        object_type="deliverable",
        object_id=deliverable_id,
        recipient=member,
        status=NotificationLogStatus.SENT,
    ).count()
    in_app_count = Notification.objects.filter(
        member=member,
        kind=Kind.DELIVERABLE_LATE,
        related_entity_type="deliverable",
        related_entity_id=deliverable_id,
    ).count()
    return max(sent_emails, in_app_count)


def run_deliverable_alerts(*, today: date | None = None, dry_run: bool = False) -> dict:
    """
    Scan active, non-validated, non-cancelled deliverables with active assignees and send:
      - REMINDER (`DELIVERABLE_REMINDER`): when `(due_date - today).days` is in
        `settings.REMINDER_DAYS_BEFORE` (default [3, 1]). Deduplicated once per
        `(deliverable, recipient, threshold)`.
      - LATE (`DELIVERABLE_LATE`): when `due_date < today`. Warning e-mail to
        assignee(s) with active department head(s) in CC. Deduplicated once per day per
        `(deliverable, recipient)` up to `settings.DELIVERABLE_LATE_MAX_WARNINGS`.

    In-app `Notification` rows are deduplicated via `data["dedupe_key"]` independently from
    `NotificationLog(status=SENT)`, so an e-mail retry after a failed transport never creates
    a duplicate in-app notification.
    """
    ref_date = today or _today_in_notification_tz()
    reminder_days = sorted(
        {int(d) for d in getattr(settings, "REMINDER_DAYS_BEFORE", [3, 1]) if int(d) > 0}
    )
    max_late_warnings = int(getattr(settings, "DELIVERABLE_LATE_MAX_WARNINGS", 5))

    active_assignments_qs = Assignment.objects.filter(is_active=True).select_related("member")
    deliverables = (
        Deliverable.objects.filter(
            Q(proposal_status__isnull=True) | Q(proposal_status=ProposalStatus.APPROVED),
            Q(effective_deadline__isnull=False) | Q(original_deadline__isnull=False),
        )
        .exclude(status__in=[DeliverableStatus.VALIDATED, DeliverableStatus.CANCELLED])
        .exclude(work_order__status__in=[WorkOrderStatus.COMPLETED, WorkOrderStatus.CANCELLED])
        .select_related("work_order__department", "work_order__project")
        .prefetch_related(Prefetch("assignments", queryset=active_assignments_qs))
        .order_by("id")
    )

    stats = {
        "reference_date": ref_date.isoformat(),
        "timezone": getattr(settings, "NOTIFICATION_TIMEZONE", "Africa/Algiers"),
        "reminder_days": reminder_days,
        "max_late_warnings": max_late_warnings,
        "dry_run": dry_run,
        "reminders_queued": 0,
        "late_warnings_queued": 0,
        "email_retries_queued": 0,
        "skipped_no_assignee": 0,
        "skipped_dedupe": 0,
        "skipped_max_warnings": 0,
    }

    dept_heads_cache: dict[int, list[int]] = {}

    for deliverable in deliverables:
        due_date = deliverable.effective_deadline or deliverable.original_deadline
        if due_date is None:
            continue

        delta_days = (due_date - ref_date).days
        is_late = delta_days < 0
        is_reminder = delta_days in reminder_days
        if not is_late and not is_reminder:
            continue

        assignees = [a.member for a in deliverable.assignments.all() if a.member and a.member.is_active]
        if not assignees:
            stats["skipped_no_assignee"] += 1
            continue

        wo = deliverable.work_order
        project_name = (
            wo.project.name
            if wo.project_id and wo.project
            else (wo.department.name if wo.department_id and wo.department else "")
        )

        if is_reminder:
            kind = Kind.DELIVERABLE_REMINDER
            dedupe_key = f"reminder:j-{delta_days}:{due_date.isoformat()}"
            head_ids: list[int] = []
            payload = {
                "title": deliverable.title,
                "code": deliverable.code or "",
                "work_order": wo.title,
                "work_order_id": wo.pk,
                "deliverable_id": deliverable.pk,
                "project": project_name,
                "due_date": due_date.isoformat(),
                "status": deliverable.status,
                "days_left": delta_days,
                "dedupe_key": dedupe_key,
            }
        else:
            kind = Kind.DELIVERABLE_LATE
            days_overdue = -delta_days
            dedupe_key = f"late:{ref_date.isoformat()}"
            dept_id = wo.department_id
            if dept_id not in dept_heads_cache:
                dept_heads_cache[dept_id] = _active_dept_head_ids(dept_id)
            head_ids = dept_heads_cache[dept_id]
            payload = {
                "title": deliverable.title,
                "code": deliverable.code or "",
                "work_order": wo.title,
                "work_order_id": wo.pk,
                "deliverable_id": deliverable.pk,
                "project": project_name,
                "due_date": due_date.isoformat(),
                "status": deliverable.status,
                "days_overdue": days_overdue,
                "dedupe_key": dedupe_key,
            }

        for member in assignees:
            already_emailed = NotificationLog.objects.filter(
                event_type=kind,
                object_type="deliverable",
                object_id=deliverable.id,
                recipient=member,
                dedupe_key=dedupe_key,
                status=NotificationLogStatus.SENT,
            ).exists()
            if already_emailed:
                stats["skipped_dedupe"] += 1
                continue

            existing_in_app = (
                Notification.objects.filter(
                    member=member,
                    kind=kind,
                    related_entity_type="deliverable",
                    related_entity_id=deliverable.id,
                    data__dedupe_key=dedupe_key,
                )
                .order_by("-id")
                .first()
            )
            if existing_in_app is not None:
                # In-app notification already exists for this dedupe window:
                # only retry e-mail if this member wants and can receive e-mails.
                if not member.email or not wants_email(member, kind):
                    stats["skipped_dedupe"] += 1
                    continue
                if not dry_run:
                    with transaction.atomic():
                        enqueue_email_for_notification(
                            existing_in_app,
                            cc=None,
                            dedupe_key=dedupe_key,
                        )
                        if is_late and head_ids:
                            head_dedupe = f"{dedupe_key}:head:m{member.pk}"
                            for head_notif in Notification.objects.filter(
                                member_id__in=[hid for hid in head_ids if hid != member.pk],
                                kind=kind,
                                related_entity_type="deliverable",
                                related_entity_id=deliverable.id,
                                data__dedupe_key=head_dedupe,
                            ).select_related("member"):
                                if not head_notif.member.email or not wants_email(head_notif.member, kind):
                                    continue
                                if not NotificationLog.objects.filter(
                                    event_type=kind,
                                    object_type="deliverable",
                                    object_id=deliverable.id,
                                    recipient=head_notif.member,
                                    dedupe_key=head_dedupe,
                                    status=NotificationLogStatus.SENT,
                                ).exists():
                                    enqueue_email_for_notification(
                                        head_notif,
                                        cc=None,
                                        dedupe_key=head_dedupe,
                                    )
                stats["email_retries_queued"] += 1
                if is_reminder:
                    stats["reminders_queued"] += 1
                else:
                    stats["late_warnings_queued"] += 1
                continue

            if is_late and max_late_warnings > 0:
                if _late_warning_count(deliverable.id, member) >= max_late_warnings:
                    stats["skipped_max_warnings"] += 1
                    continue

            if not dry_run:
                with transaction.atomic():
                    # SEC-H15: Never expose department heads' e-mail addresses via CC: on member alerts;
                    # send member notification directly and notify active department heads separately.
                    notify(
                        kind,
                        [member],
                        target=("deliverable", deliverable.id),
                        data=payload,
                        cc=None,
                        dedupe_key=dedupe_key,
                    )
                    if is_late and head_ids:
                        separate_heads = [hid for hid in head_ids if hid != member.pk]
                        if separate_heads:
                            head_dedupe = f"{dedupe_key}:head:m{member.pk}"
                            existing_head_notifs = set(
                                Notification.objects.filter(
                                    member_id__in=separate_heads,
                                    kind=kind,
                                    related_entity_type="deliverable",
                                    related_entity_id=deliverable.id,
                                    data__dedupe_key=head_dedupe,
                                ).values_list("member_id", flat=True)
                            )
                            to_notify_heads = [hid for hid in separate_heads if hid not in existing_head_notifs]
                            if to_notify_heads:
                                notify(
                                    kind,
                                    to_notify_heads,
                                    target=("deliverable", deliverable.id),
                                    data={**payload, "dedupe_key": head_dedupe},
                                    cc=None,
                                    dedupe_key=head_dedupe,
                                )
            if is_reminder:
                stats["reminders_queued"] += 1
            else:
                stats["late_warnings_queued"] += 1

    return stats
