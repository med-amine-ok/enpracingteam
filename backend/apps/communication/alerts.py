"""
The deadlines of the Deliverables, once a day (manage.py send_deliverable_alerts), in the app and by e-mail.

Who hears what:
- before the deadline, the people assigned: once per step of `settings.REMINDER_DAYS_BEFORE` (3 days, then 1). A step
  whose day was missed (the job did not run) is caught up the next day, until the deadline itself;
- once it is past, the people assigned: once a day, `settings.DELIVERABLE_LATE_MAX_WARNINGS` times at most;
- once it is past, the department's leaders and the project manager: once per deadline, however many are assigned;
- a draft, or a Deliverable with nobody assigned: its leaders only, who alone can act.
Nothing once it is submitted, nor while a blocker confirmed by a Head stops all the work. A deadline that moves
(relief) starts again from the beginning.

Timezone-aware using `settings.NOTIFICATION_TIMEZONE` (default: Africa/Algiers).
Deduplicates in-app notifications separately from e-mail delivery (`NotificationLog`), so
retrying after a temporary SMTP/Brevo outage re-sends the e-mail without ever duplicating
the in-app `Notification`.
"""
from __future__ import annotations

from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone

from apps.communication.emails import wants_email
from apps.communication.models import (
    Notification,
    NotificationKind as Kind,
    NotificationLog,
    NotificationLogStatus,
)
from apps.communication.notify import enqueue_email_for_notification, notify, unit_leaders
from apps.task_management.models import (
    Assignment,
    Blocker,
    BlockerImpact,
    BlockerStatus,
    DeliverableStatus,
    WorkOrderStatus,
)
from apps.task_management.services.figures import DELIVERED, official_deliverables

QUEUED, RETRIED, SKIPPED = "queued", "retried", "skipped"


def _today_in_notification_tz() -> date:
    tz_name = getattr(settings, "NOTIFICATION_TIMEZONE", "Africa/Algiers")
    return timezone.now().astimezone(ZoneInfo(tz_name)).date()


def _due_deliverables(last_day: date):
    """Those still to deliver whose deadline is past or at most on `last_day`."""
    stopped = Blocker.objects.filter(
        status=BlockerStatus.OPEN, impact=BlockerImpact.FULL, validation__impact_confirmed=True,
        deliverable__isnull=False,
    )
    return (
        official_deliverables()
        .filter(deadline__lte=last_day)
        .exclude(status__in=DELIVERED)
        .exclude(work_order__status=WorkOrderStatus.COMPLETED)
        .exclude(pk__in=stopped.values("deliverable_id"))
        .select_related("work_order__department", "work_order__project__project_manager")
        .prefetch_related(
            Prefetch("assignments", queryset=Assignment.objects.filter(is_active=True).select_related("member"))
        )
        .order_by("id")
    )


def _emailed(kind, deliverable, member, **key):
    return NotificationLog.objects.filter(
        event_type=kind, object_type="deliverable", object_id=deliverable.pk, recipient=member,
        status=NotificationLogStatus.SENT, **key,
    )


def _told(kind, deliverable, member, **key):
    return Notification.objects.filter(
        member=member, kind=kind, related_entity_type="deliverable", related_entity_id=deliverable.pk, **key,
    )


def _tell(kind, deliverable, member, payload, dedupe_key, *, dry_run, limit=None) -> str:
    """One message to one person, once per `dedupe_key`; only its e-mail again when that one failed. `limit`: a
    prefix of the keys, and how many of them at most."""
    if _emailed(kind, deliverable, member, dedupe_key=dedupe_key).exists():
        return SKIPPED
    existing = _told(kind, deliverable, member, data__dedupe_key=dedupe_key).order_by("-id").first()
    if existing is not None:
        # In the app already: only its e-mail again, if this member wants and can receive e-mails.
        if not member.email or not wants_email(member, kind):
            return SKIPPED
        if not dry_run:
            with transaction.atomic():
                existing.data = {**payload, "dedupe_key": dedupe_key}  # the days left or late are those of today
                existing.save(update_fields=["data"])
                enqueue_email_for_notification(existing, dedupe_key=dedupe_key)
        return RETRIED
    if limit is not None:
        prefix, maximum = limit
        sent = max(
            _emailed(kind, deliverable, member, dedupe_key__startswith=prefix).count(),
            _told(kind, deliverable, member, data__dedupe_key__startswith=prefix).count(),
        )
        if maximum > 0 and sent >= maximum:
            return "limited"
    if not dry_run:
        with transaction.atomic():
            # SEC-H15: one e-mail each, never a CC that would show somebody's address.
            notify(kind, [member], target=("deliverable", deliverable.pk), data=payload, dedupe_key=dedupe_key)
    return QUEUED


def run_deliverable_alerts(*, today: date | None = None, dry_run: bool = False) -> dict:
    """Sends the reminders and warnings of the day (see the module). `skipped_no_assignee`: nobody assigned, and no
    leader to tell."""
    ref_date = today or _today_in_notification_tz()
    reminder_days = sorted(
        {int(d) for d in getattr(settings, "REMINDER_DAYS_BEFORE", [3, 1]) if int(d) > 0}
    )
    max_late_warnings = int(getattr(settings, "DELIVERABLE_LATE_MAX_WARNINGS", 5))
    stats = {
        "reference_date": ref_date.isoformat(),
        "timezone": getattr(settings, "NOTIFICATION_TIMEZONE", "Africa/Algiers"),
        "reminder_days": reminder_days,
        "max_late_warnings": max_late_warnings,
        "dry_run": dry_run,
        "reminders_queued": 0,
        "late_warnings_queued": 0,
        "leaders_told": 0,
        "email_retries_queued": 0,
        "skipped_no_assignee": 0,
        "skipped_dedupe": 0,
        "skipped_max_warnings": 0,
    }
    leaders_of: dict[int, list] = {}
    last_day = ref_date + timedelta(days=max(reminder_days, default=-1))

    for deliverable in _due_deliverables(last_day):
        work_order = deliverable.work_order
        due = deliverable.deadline
        delta_days = (due - ref_date).days
        is_late = delta_days < 0
        # The step it is in: with 3 and 1, the third and second days before are the first step.
        step = None if is_late else next((days for days in reminder_days if delta_days <= days), None)
        if not is_late and step is None:
            continue

        if work_order.department_id not in leaders_of:
            leaders_of[work_order.department_id] = unit_leaders(work_order.department)
        leaders = leaders_of[work_order.department_id]
        assignees = [a.member for a in deliverable.assignments.all() if a.member.is_active]
        payload = {
            "title": deliverable.title,
            "code": deliverable.code or "",
            "work_order": work_order.title,
            "work_order_id": work_order.pk,
            "deliverable_id": deliverable.pk,
            "project": work_order.project.name if work_order.project_id else work_order.department.name,
            "due_date": due.isoformat(),
            "status": deliverable.status,
        }
        if is_late:
            kind = Kind.DELIVERABLE_LATE
            payload["days_overdue"] = -delta_days
            prefix = f"late:{due.isoformat()}:"
            key, leaders_key = f"{prefix}{ref_date.isoformat()}", f"leaders:{due.isoformat()}"
            limit = (prefix, max_late_warnings)
        else:
            kind = Kind.DELIVERABLE_REMINDER
            payload["days_left"] = delta_days
            key = leaders_key = f"reminder:j-{step}:{due.isoformat()}"
            limit = None

        if not assignees:
            payload["issue"] = "unassigned"
        elif deliverable.status == DeliverableStatus.DRAFT:
            payload["issue"] = "draft"
        if "issue" in payload:
            if not leaders:
                stats["skipped_no_assignee"] += 1
            assignees, others = [], leaders
        elif is_late:
            manager = work_order.project.project_manager if work_order.project_id else None
            others = [*leaders, manager]
        else:
            others = []

        for member in assignees:
            outcome = _tell(kind, deliverable, member, payload, key, dry_run=dry_run, limit=limit)
            if outcome == SKIPPED:
                stats["skipped_dedupe"] += 1
            elif outcome == "limited":
                stats["skipped_max_warnings"] += 1
            else:
                stats["late_warnings_queued" if is_late else "reminders_queued"] += 1
                stats["email_retries_queued"] += outcome == RETRIED
        already = {member.pk for member in assignees}
        for member in others:
            if member is None or not member.is_active or member.pk in already:
                continue
            already.add(member.pk)
            outcome = _tell(kind, deliverable, member, payload, leaders_key, dry_run=dry_run)
            stats["leaders_told"] += outcome in (QUEUED, RETRIED)

    return stats
