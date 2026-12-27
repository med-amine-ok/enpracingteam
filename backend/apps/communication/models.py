from django.db import models
from django.utils.translation import gettext_lazy as _


class Announcement(models.Model):
    title = models.CharField(_("title"), max_length=255)
    body = models.TextField(_("text"))
    posted_by = models.ForeignKey(
        "members.Member", on_delete=models.PROTECT, related_name="announcements", verbose_name=_("posted by")
    )
    # NULL = club-wide announcement.
    org_unit = models.ForeignKey(
        "members.OrgUnit", null=True, blank=True,
        on_delete=models.PROTECT, related_name="announcements", verbose_name=_("organisational unit"),
    )
    posted_at = models.DateTimeField(_("posted at"), auto_now_add=True)

    class Meta:
        verbose_name = _("announcement")
        verbose_name_plural = _("announcements")
        ordering = ["-posted_at"]
        indexes = [models.Index(fields=["-posted_at"], name="idx_announcement_posted_at")]

    def __str__(self):
        return self.title


class NotificationKind(models.TextChoices):
    """What happened. The screens write the sentence in the reader's language from `kind` and
    `data`; e-mails are written by apps/communication/emails.py."""

    MESSAGE = "message", _("Message")
    VALIDATION_REQUESTED = "validation_requested", _("Validation awaited")
    VALIDATION_SIGNED = "validation_signed", _("Validation signed")
    PURCHASE_APPROVAL_REQUESTED = "purchase_approval_requested", _("Purchase to approve")
    PURCHASE_TO_ORDER = "purchase_to_order", _("Purchase to order")
    PURCHASE_UPDATED = "purchase_updated", _("Purchase request update")
    STOCK_LOW = "stock_low", _("Low stock")
    BUDGET_EXCEEDED = "budget_exceeded", _("Budget exceeded")
    # The sponsors (apps/finance/sponsors.py).
    SPONSOR_ASSIGNED = "sponsor_assigned", _("Sponsor to follow")
    SPONSOR_FOLLOW_UP = "sponsor_follow_up", _("Sponsor to contact again")
    SPONSOR_EXPIRING = "sponsor_expiring", _("Sponsor agreement ending")
    # The sessions and their attendance (decision D-013).
    MEETING_SCHEDULED = "meeting_scheduled", _("Session scheduled")
    MEETING_UPDATED = "meeting_updated", _("Session changed")
    MEETING_REMINDER = "meeting_reminder", _("Session reminder")
    EXCUSE_REQUESTED = "excuse_requested", _("Excuse to decide")
    EXCUSE_DECIDED = "excuse_decided", _("Excuse decided")
    ACTION_ASSIGNED = "action_assigned", _("Action assigned to you")
    MINUTES_PUBLISHED = "minutes_published", _("Minutes published")
    # The documents and their versions (decision D-015).
    # No longer created since D-020 (nothing is reviewed): kept for the notifications saved before.
    DOCUMENT_REVIEW_REQUESTED = "document_review_requested", _("Document to review")
    DOCUMENT_REVIEWED = "document_reviewed", _("Document reviewed")
    # The workshop (decision D-016).
    LOAN_REQUESTED = "loan_requested", _("Loan to decide")
    LOAN_DECIDED = "loan_decided", _("Loan decided")
    LOAN_OVERDUE = "loan_overdue", _("Loan overdue")
    LOAN_RETURN_ASKED = "loan_return_asked", _("Return of a loan asked")
    RESERVATION_CANCELLED = "reservation_cancelled", _("Reservation cancelled")
    CERTIFICATION_GRANTED = "certification_granted", _("Machine certification")
    # The monthly ranking (decision D-017).
    CONTRIBUTION_PROPOSED = "contribution_proposed", _("Contribution points to decide")
    CONTRIBUTION_DECIDED = "contribution_decided", _("Contribution points decided")
    RANKING_PUBLISHED = "ranking_published", _("Ranking published")
    RANKING_TO_PUBLISH = "ranking_to_publish", _("Ranking to publish")
    # Warnings and exclusions (decision D-018).
    WARNING_REPORTED = "warning_reported", _("Breach reported")
    WARNING_ISSUED = "warning_issued", _("Warning given")  # not "Warning": the dashboard's alerts
    EXCLUSION_PENDING = "exclusion_pending", _("Exclusion to confirm")
    # Goals, trainings and volunteering (decision D-019).
    OBJECTIVE_SET = "objective_set", _("New goal")
    TRAINING_PLANNED = "training_planned", _("Training planned")
    VOLUNTEERING_TO_VALIDATE = "volunteering_to_validate", _("Volunteering to validate")
    VOLUNTEERING_DECIDED = "volunteering_decided", _("Volunteering decided")
    VOLUNTEERING_REMINDER = "volunteering_reminder", _("Volunteering of the month")
    # Work Orders, Deliverables, dependencies and blockers (documentation/documentation_Tasks): `data.event`
    # says which (apps/task_management/services/notify.py); never anything about scoring.
    WORK_EVENT = "work_event", _("Work update")
    # Engineering Bill of Materials approval workflow (apps.bom).
    BOM_SUBMITTED = "bom_submitted", _("BOM submitted")
    BOM_APPROVED = "bom_approved", _("BOM approved")
    BOM_CHANGES_REQUESTED = "bom_changes_requested", _("BOM changes requested")
    # Scheduled deliverable deadline reminders & overdue warnings (apps.communication.alerts).
    DELIVERABLE_REMINDER = "deliverable_reminder", _("Deliverable due soon")
    DELIVERABLE_LATE = "deliverable_late", _("Deliverable overdue")


class Notification(models.Model):
    member = models.ForeignKey(
        "members.Member", on_delete=models.CASCADE, related_name="notifications", verbose_name=_("member")
    )
    kind = models.CharField(_("kind"), max_length=30, choices=NotificationKind.choices, default=NotificationKind.MESSAGE)
    # Who acted (empty for the daily deadline reminders).
    actor = models.ForeignKey(
        "members.Member", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name=_("by")
    )
    # Written by hand (kind "message"); the other kinds are written from `data`.
    message = models.CharField(_("message"), max_length=500, blank=True)
    # What the sentence needs: a title, project name, due date…
    data = models.JSONField(_("details"), default=dict, blank=True)
    is_read = models.BooleanField(_("read"), default=False)
    # Loose pointer to the related record (e.g. 'deliverable', 42). Not a real FK.
    related_entity_type = models.CharField(_("related record type"), max_length=50, blank=True)
    related_entity_id = models.BigIntegerField(_("related record ID"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("notification")
        verbose_name_plural = _("notifications")
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["member", "-created_at"], name="idx_notif_member_created"),
            models.Index(
                fields=["member"], condition=models.Q(is_read=False), name="idx_notif_member_unread"
            ),
        ]

    def __str__(self):
        return self.message[:50] or str(self.get_kind_display())


class MediaContact(models.Model):
    journalist_name = models.CharField(_("journalist name"), max_length=255)
    channel_name = models.CharField(_("media outlet"), max_length=255, blank=True)
    contact_info = models.CharField(_("contact details"), max_length=255, blank=True)
    handled_by = models.ForeignKey(
        "members.Member", null=True, blank=True,
        on_delete=models.PROTECT, related_name="media_contacts", verbose_name=_("handled by"),
    )
    posted_video_link = models.URLField(_("published video link"), max_length=500, blank=True)
    remarks = models.TextField(_("remarks"), blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("media contact")
        verbose_name_plural = _("media contacts")

    def __str__(self):
        return self.journalist_name


class NotificationEventType(models.TextChoices):
    """Canonical event types recorded in `NotificationLog` across task_management, BOM, and ERP e-mails."""

    # Task management & deliverable alerts
    WORK_ORDER_ASSIGNED = "work_order_assigned", _("Work order assigned")
    DELIVERABLE_ASSIGNED = "deliverable_assigned", _("Deliverable assigned")
    WORK_ORDER_PROPOSED = "work_order_proposed", _("Work order proposal")
    DELIVERABLE_PROPOSED = "deliverable_proposed", _("Deliverable proposal")
    PROPOSAL_ACCEPTED = "proposal_accepted", _("Proposal accepted")
    PROPOSAL_REJECTED = "proposal_rejected", _("Proposal rejected")
    DELIVERABLE_STARTED = "deliverable_started", _("Deliverable started")
    DELIVERABLE_SUBMITTED = "deliverable_submitted", _("Deliverable submitted")
    DELIVERABLE_FINISHED = "deliverable_finished", _("Deliverable finished")
    DELIVERABLE_REMINDER = "deliverable_reminder", _("Deliverable due soon")
    DELIVERABLE_LATE = "deliverable_late", _("Deliverable overdue")
    WORK_EVENT = "work_event", _("Work update")
    # BOM workflow
    BOM_SUBMITTED = "bom_submitted", _("BOM submitted")
    BOM_APPROVED = "bom_approved", _("BOM approved")
    BOM_CHANGES_REQUESTED = "bom_changes_requested", _("BOM changes requested")
    # Core ERP e-mailed notification kinds
    VALIDATION_REQUESTED = "validation_requested", _("Validation awaited")
    # No longer sent (tasks became work orders): kept to read the e-mails logged before.
    TASK_ASSIGNED = "task_assigned", _("Task assigned")
    TASK_DUE_SOON = "task_due_soon", _("Due soon")
    TASK_OVERDUE = "task_overdue", _("Overdue")
    TASK_SUBMITTED = "task_submitted", _("Task submitted")
    TASK_REVISION = "task_revision", _("Task to rework")
    BLOCKER_DECLARED = "blocker_declared", _("Blocker declared")
    PURCHASE_APPROVAL_REQUESTED = "purchase_approval_requested", _("Purchase to approve")
    PURCHASE_TO_ORDER = "purchase_to_order", _("Purchase to order")
    STOCK_LOW = "stock_low", _("Low stock")
    BUDGET_EXCEEDED = "budget_exceeded", _("Budget exceeded")
    # The sponsors (apps/finance/sponsors.py).
    SPONSOR_ASSIGNED = "sponsor_assigned", _("Sponsor to follow")
    SPONSOR_FOLLOW_UP = "sponsor_follow_up", _("Sponsor to contact again")
    SPONSOR_EXPIRING = "sponsor_expiring", _("Sponsor agreement ending")
    MEETING_SCHEDULED = "meeting_scheduled", _("Session scheduled")
    MEETING_UPDATED = "meeting_updated", _("Session changed")
    MEETING_REMINDER = "meeting_reminder", _("Session reminder")
    ACTION_ASSIGNED = "action_assigned", _("Action assigned to you")
    LOAN_REQUESTED = "loan_requested", _("Loan to decide")
    LOAN_OVERDUE = "loan_overdue", _("Loan overdue")
    LOAN_RETURN_ASKED = "loan_return_asked", _("Return of a loan asked")
    RESERVATION_CANCELLED = "reservation_cancelled", _("Reservation cancelled")
    RANKING_PUBLISHED = "ranking_published", _("Ranking published")
    RANKING_TO_PUBLISH = "ranking_to_publish", _("Ranking to publish")
    WARNING_REPORTED = "warning_reported", _("Breach reported")
    WARNING_ISSUED = "warning_issued", _("Warning given")
    EXCLUSION_PENDING = "exclusion_pending", _("Exclusion to confirm")
    VOLUNTEERING_REMINDER = "volunteering_reminder", _("Volunteering of the month")
    WELCOME = "welcome", _("Welcome e-mail")


class NotificationLogStatus(models.TextChoices):
    SENT = "sent", _("Sent")
    FAILED = "failed", _("Failed")


class NotificationLog(models.Model):
    """Immutable audit and deduplication ledger for every notification e-mail attempt."""

    event_type = models.CharField(_("event type"), max_length=50, choices=NotificationEventType.choices)
    recipient = models.ForeignKey(
        "members.Member",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notification_logs",
        verbose_name=_("recipient"),
    )
    recipient_email = models.EmailField(_("recipient e-mail"), blank=True, default="")
    cc_emails = models.JSONField(_("CC e-mails"), default=list, blank=True)
    object_type = models.CharField(_("related record type"), max_length=50, blank=True, default="")
    object_id = models.BigIntegerField(_("related record ID"), null=True, blank=True)
    dedupe_key = models.CharField(_("deduplication key"), max_length=120, blank=True, default="")
    subject = models.CharField(_("subject"), max_length=255, blank=True, default="")
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=NotificationLogStatus.choices,
        default=NotificationLogStatus.SENT,
    )
    error = models.TextField(_("error"), blank=True, default="")
    sent_at = models.DateTimeField(_("sent at"), auto_now_add=True)

    class Meta:
        verbose_name = _("notification log")
        verbose_name_plural = _("notification logs")
        ordering = ["-sent_at", "-id"]
        indexes = [
            models.Index(
                fields=["event_type", "object_type", "object_id", "dedupe_key"],
                name="idx_notiflog_dedupe",
            ),
            models.Index(fields=["recipient", "-sent_at"], name="idx_notiflog_recip_sent"),
            models.Index(fields=["status", "-sent_at"], name="idx_notiflog_status_sent"),
        ]

    def __str__(self):
        return f"[{self.status}] {self.event_type} -> {self.recipient_email or self.recipient_id}"
