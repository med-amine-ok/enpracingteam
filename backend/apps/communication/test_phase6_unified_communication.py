"""
Phase 6 Unified Communication Tests:
- NotificationLog audit trail (SENT & FAILED), read-only Django Admin
- Branded HTML + plain-text email templates in fr/en/ar (with RTL dir="rtl" for Arabic)
- FORBIDDEN_RANKING_TERMS guard across operational BOM & deliverable emails
- BOM workflow (submit / approve / request_changes) end-to-end notifications & HTML emails
- GET /api/notifications/?entity_type=... single and comma-separated filtering
- send_deliverable_alerts (--dry-run, --date, J-3/J-1 reminders, overdue warnings w/ Dept Head CC,
  max warning cap, deduplication, muted email topic respect, AND failed-email retry without
  creating duplicate in-app Notification rows!)
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.admin.sites import AdminSite
from django.core import mail
from django.core.management import CommandError, call_command
from django.test import RequestFactory, override_settings
from rest_framework.test import APITestCase

from apps.bom.models import BomDocument, BomStatus, BomTemplate
from apps.bom.services.workflow_service import BomWorkflowService
from apps.communication.admin import NotificationLogAdmin
from apps.communication.guards import assert_no_ranking_terms, contains_forbidden_ranking_terms
from apps.communication.models import (
    Notification,
    NotificationKind as Kind,
    NotificationLog,
    NotificationLogStatus,
)
from apps.members.models import (
    EmailTopic,
    Member,
    MemberRoleType,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
    RoleScope,
)
from apps.projects.models import Project, ProjectHierarchyRole, ProjectStatus, ProjectType
from apps.task_management.models import (
    Assignment,
    Deliverable,
    DeliverableStatus,
    ProposalStatus,
    Season,
    WorkOrder,
    WorkOrderStatus,
)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_URL="https://erp.enpracing.team",
    DEFAULT_FROM_EMAIL="noreply@enpracing.team",
    NOTIFICATION_TIMEZONE="Africa/Algiers",
    REMINDER_DAYS_BEFORE=[3, 1],
    DELIVERABLE_LATE_MAX_WARNINGS=2,
)
class Phase6UnifiedCommunicationTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.season = Season.objects.create(code="s2027-p6", year=2027, label="2026-2027", is_active=True)
        cls.dept_proj = OrgUnit.objects.create(
            code="dept-proj-p6", name="Project Dept", type=OrgUnitType.CLUB_DEPARTMENT
        )
        cls.fs_team = OrgUnit.objects.create(
            code="fs-team-p6", name="FS Team", type=OrgUnitType.TECHNICAL_TEAM, parent=cls.dept_proj
        )
        cls.dept = OrgUnit.objects.create(
            code="fs-chassis-p6", name="Chassis & Ergonomics", type=OrgUnitType.TECHNICAL_DEPARTMENT, parent=cls.fs_team
        )
        cls.head_role = Role.objects.create(
            code="head-p6",
            name="Department Head",
            role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
            scope=RoleScope.TECHNICAL,
            is_leadership=True,
        )
        cls.member_role = Role.objects.create(
            code="member-p6",
            name="Engineer",
            role_type=MemberRoleType.MEMBER,
            scope=RoleScope.TECHNICAL,
        )
        cls.pm = Member.objects.create_user(
            email="pm.p6@example.invalid", first_name="Nadia", last_name="PM", language="en"
        )
        cls.head = Member.objects.create_user(
            email="head.p6@example.invalid", first_name="Karim", last_name="Chef", language="fr"
        )
        cls.engineer = Member.objects.create_user(
            email="eng.p6@example.invalid", first_name="Amine", last_name="Eng", language="fr"
        )
        cls.ar_engineer = Member.objects.create_user(
            email="ar.p6@example.invalid", first_name="Youssef", last_name="Ar", language="ar"
        )
        cls.bom_template = BomTemplate.objects.create(
            code="fs-p6-tpl",
            name="Formula Student BOM Template",
            default_currency="EUR",
        )
        cls.project = Project.objects.create(
            code="ic-2027-p6",
            name="Formula Student IC 2027",
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            org_unit=cls.fs_team,
            project_manager=cls.pm,
            status=ProjectStatus.ACTIVE,
            season=cls.season,
        )
        Membership.objects.create(member=cls.head, org_unit=cls.dept, role=cls.head_role, is_primary=True)
        Membership.objects.create(member=cls.engineer, org_unit=cls.dept, role=cls.member_role, is_primary=True)
        Membership.objects.create(member=cls.ar_engineer, org_unit=cls.dept, role=cls.member_role, is_primary=True)

    def _assert_outbox_ranking_safe(self):
        for msg in mail.outbox:
            def _clean(text: str) -> str:
                return text.replace("Formula Student", "FS")

            self.assertEqual(contains_forbidden_ranking_terms(_clean(msg.subject)), [], msg.subject)
            self.assertEqual(contains_forbidden_ranking_terms(_clean(msg.body)), [], msg.body)
            self.assertNotIn("&#x27;", msg.body)
            alts = getattr(msg, "alternatives", [])
            self.assertTrue(any(mime == "text/html" for _body, mime in alts), "Missing text/html alternative")
            for alt_body, _mime in alts:
                self.assertEqual(contains_forbidden_ranking_terms(_clean(alt_body)), [], alt_body)

    def _make_deliverable(
        self,
        *,
        title: str,
        deadline: date,
        assignees: list[Member],
        status: str = DeliverableStatus.IN_PROGRESS,
        wo_status: str = WorkOrderStatus.ACTIVE,
        proposal_status: str | None = ProposalStatus.APPROVED,
    ) -> Deliverable:
        wo = WorkOrder.objects.create(
            season=self.season,
            department=self.dept,
            project=self.project,
            title=f"WO {title}",
            budget_tier=3,
            status=wo_status,
            proposal_status=ProposalStatus.APPROVED,
            created_by=self.head,
        )
        deliverable = Deliverable.objects.create(
            work_order=wo,
            title=title,
            weight=Decimal("100.000"),
            status=status,
            start_date=deadline - timedelta(days=10),
            original_deadline=deadline,
            effective_deadline=deadline,
            proposal_status=proposal_status,
            created_by=self.head,
        )
        for member in assignees:
            Assignment.objects.create(deliverable=deliverable, member=member, is_active=True)
        return deliverable

    def test_ranking_guard_detects_forbidden_terms_and_allows_explicit_phrases(self):
        self.assertEqual(contains_forbidden_ranking_terms("Your quality mark is 4 and score 90"), ["score", "quality mark"])
        self.assertEqual(contains_forbidden_ranking_terms("Formula Student IC 2027"), ["formula"])
        self.assertEqual(
            contains_forbidden_ranking_terms("Formula Student IC 2027", allow_phrases=["Formula Student"]),
            [],
        )
        with self.assertRaises(ValueError):
            assert_no_ranking_terms("You earned 10 points", context="test")

    def test_bom_workflow_creates_notifications_branded_html_emails_and_logs(self):
        bom = BomDocument.objects.create(
            project=self.project,
            template=self.bom_template,
            code="ic-chassis-bom",
            title="Chassis Main BOM",
            status=BomStatus.DRAFT,
            created_by=self.ar_engineer,
        )

        # 1. Submit -> notifies PM (English)
        with self.captureOnCommitCallbacks(execute=True):
            BomWorkflowService.submit(bom, actor=self.ar_engineer)

        notif = Notification.objects.get(kind=Kind.BOM_SUBMITTED, member=self.pm)
        self.assertEqual((notif.related_entity_type, notif.related_entity_id), ("bom", bom.id))
        self.assertEqual(notif.data["bom"], "Chassis Main BOM")
        self.assertEqual(notif.data["revision"], "r1")
        self.assertEqual(len(mail.outbox), 1)
        msg = mail.outbox[0]
        self.assertEqual(msg.to, [self.pm.email])
        self.assertIn(f"https://erp.enpracing.team/en/bom/{bom.id}", msg.body)
        html_body = msg.alternatives[0][0]
        self.assertIn('lang="en" dir="ltr"', html_body)
        self.assertIn("Chassis Main BOM", html_body)
        self._assert_outbox_ranking_safe()

        log = NotificationLog.objects.get(event_type=Kind.BOM_SUBMITTED, recipient=self.pm)
        self.assertEqual(log.status, NotificationLogStatus.SENT)
        self.assertEqual((log.object_type, log.object_id), ("bom", bom.id))

        # 2. Request changes -> notifies creator (Arabic RTL!) with review comment
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            BomWorkflowService.request_changes(bom, actor=self.pm, comment="Add fastener pricing")

        change_notif = Notification.objects.get(kind=Kind.BOM_CHANGES_REQUESTED, member=self.ar_engineer)
        self.assertEqual(change_notif.data["reason"], "Add fastener pricing")
        self.assertEqual(len(mail.outbox), 1)
        ar_msg = mail.outbox[0]
        self.assertEqual(ar_msg.to, [self.ar_engineer.email])
        self.assertIn(f"https://erp.enpracing.team/ar/bom/{bom.id}", ar_msg.body)
        ar_html = ar_msg.alternatives[0][0]
        self.assertIn('lang="ar" dir="rtl"', ar_html)
        self.assertIn("#b91c1c", ar_html)  # warning styling
        self.assertIn("Add fastener pricing", ar_html)
        self._assert_outbox_ranking_safe()

        # 3. Re-submit and approve -> notifies creator (Arabic RTL)
        with self.captureOnCommitCallbacks(execute=True):
            BomWorkflowService.submit(bom, actor=self.ar_engineer)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            BomWorkflowService.approve(bom, actor=self.pm)

        self.assertTrue(Notification.objects.filter(kind=Kind.BOM_APPROVED, member=self.ar_engineer).exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.ar_engineer.email])
        self._assert_outbox_ranking_safe()

    def test_notifications_api_supports_entity_type_filter(self):
        n_bom = Notification.objects.create(
            member=self.engineer,
            kind=Kind.BOM_APPROVED,
            data={"bom": "Test BOM", "revision": "r1", "project": "Formula Student IC 2027"},
            related_entity_type="bom",
            related_entity_id=10,
        )
        n_del = Notification.objects.create(
            member=self.engineer,
            kind=Kind.DELIVERABLE_REMINDER,
            data={"title": "Spaceframe CAD", "due_date": "2027-01-10", "days_left": 3},
            related_entity_type="deliverable",
            related_entity_id=20,
        )
        Notification.objects.create(
            member=self.engineer,
            kind=Kind.PURCHASE_TO_ORDER,
            data={"part": "Other", "quantity": 1, "requester": "Someone"},
            related_entity_type="purchase_request",
            related_entity_id=30,
        )

        self.client.force_authenticate(self.engineer)
        bom_only = self.client.get("/api/notifications/?entity_type=bom").json()["results"]
        self.assertEqual([r["id"] for r in bom_only], [n_bom.id])

        multi = self.client.get("/api/notifications/?entity_type=bom,deliverable").json()["results"]
        self.assertEqual({r["id"] for r in multi}, {n_bom.id, n_del.id})

    def test_deliverable_alerts_reminders_overdue_head_cc_cap_and_dry_run(self):
        ref = date(2026, 12, 10)
        d_j3 = self._make_deliverable(title="Spaceframe CAD", deadline=ref + timedelta(days=3), assignees=[self.engineer])
        d_j1 = self._make_deliverable(title="Harness Routing", deadline=ref + timedelta(days=1), assignees=[self.engineer])
        self._make_deliverable(title="Far Future", deadline=ref + timedelta(days=7), assignees=[self.engineer])
        d_late = self._make_deliverable(title="Brake Caliper FEA", deadline=ref - timedelta(days=2), assignees=[self.engineer])
        # Validated: nothing. Nobody assigned: its head only, who alone can act.
        self._make_deliverable(
            title="Already Validated",
            deadline=ref - timedelta(days=1),
            assignees=[self.engineer],
            status=DeliverableStatus.VALIDATED,
        )
        self._make_deliverable(
            title="No Assignee",
            deadline=ref - timedelta(days=1),
            assignees=[],
        )

        # Dry run creates zero notifications and zero emails
        out = StringIO()
        call_command("send_deliverable_alerts", "--dry-run", "--date", ref.isoformat(), stdout=out)
        self.assertIn("DRY-RUN", out.getvalue())
        self.assertIn("reminders=2, late_warnings=1", out.getvalue())
        self.assertEqual(Notification.objects.count(), 0)
        self.assertEqual(NotificationLog.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

        # Real run on ref_date
        out = StringIO()
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_deliverable_alerts", "--date", ref.isoformat(), stdout=out)

        self.assertIn("reminders=2, late_warnings=1", out.getvalue())
        self.assertEqual(Notification.objects.filter(kind=Kind.DELIVERABLE_REMINDER).count(), 2)
        # SEC-H15: assignee and department head receive separate notifications/emails (no CC header).
        self.assertEqual(Notification.objects.filter(kind=Kind.DELIVERABLE_LATE, member=self.engineer).count(), 1)
        # The head: that one, and the one nobody is assigned to. The project manager: that one.
        self.assertEqual(Notification.objects.filter(kind=Kind.DELIVERABLE_LATE, member=self.head).count(), 2)
        self.assertEqual(Notification.objects.filter(kind=Kind.DELIVERABLE_LATE, member=self.pm).count(), 1)
        self.assertEqual(len(mail.outbox), 6)
        self._assert_outbox_ranking_safe()

        # Check URLs and separate head email (no CC header) on overdue warning
        late_msgs = [m for m in mail.outbox if "Brake Caliper FEA" in m.subject]
        self.assertEqual(len(late_msgs), 3)
        late_msg = next(m for m in late_msgs if m.to == [self.engineer.email])
        head_late_msg = next(m for m in late_msgs if m.to == [self.head.email])
        self.assertEqual(late_msg.cc, [])
        self.assertEqual(head_late_msg.cc, [])
        self.assertIn(f"https://erp.enpracing.team/fr/work/deliverables/{d_late.id}", late_msg.body)
        self.assertIn("#b91c1c", late_msg.alternatives[0][0])

        j3_msg = next(m for m in mail.outbox if "Spaceframe CAD" in m.subject)
        self.assertEqual(j3_msg.cc, [])
        self.assertIn(f"https://erp.enpracing.team/fr/work/deliverables/{d_j3.id}", j3_msg.body)
        self.assertIn(f"https://erp.enpracing.team/fr/work/deliverables/{d_j1.id}", next(m for m in mail.outbox if "Harness Routing" in m.subject).body)

        # Re-run on same date: completely deduplicated
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_deliverable_alerts", "--date", ref.isoformat(), stdout=StringIO())
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(Notification.objects.count(), 6)

        # Next day (warning #2 of max 2)
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_deliverable_alerts", "--date", (ref + timedelta(days=1)).isoformat(), stdout=StringIO())
        self.assertEqual(
            Notification.objects.filter(kind=Kind.DELIVERABLE_LATE, member=self.engineer, related_entity_id=d_late.id).count(),
            2,
        )
        self.assertEqual([m.to for m in mail.outbox], [[self.engineer.email]])  # the leaders were told already

        # Third day: d_late hits DELIVERABLE_LATE_MAX_WARNINGS=2 cap -> skipped!
        # Meanwhile d_j3 reaches J-1 (1 reminder) and d_j1 becomes 1 day overdue (1 warning).
        mail.outbox.clear()
        out3 = StringIO()
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_deliverable_alerts", "--date", (ref + timedelta(days=2)).isoformat(), stdout=out3)
        self.assertIn("skipped_max=1", out3.getvalue())
        self.assertFalse(any("Brake Caliper FEA" in m.subject for m in mail.outbox))
        self.assertEqual(
            Notification.objects.filter(kind=Kind.DELIVERABLE_LATE, member=self.engineer, related_entity_id=d_late.id).count(),
            2,
        )
        self.assertTrue(any("Spaceframe CAD" in m.subject for m in mail.outbox))
        self.assertTrue(any("Harness Routing" in m.subject for m in mail.outbox))

    def test_failed_email_retry_does_not_duplicate_in_app_notification(self):
        """Regression fix over Project B: SMTP outage followed by retry creates 1 in-app Notification, not 2."""
        ref = date(2026, 12, 15)
        d_late = self._make_deliverable(
            title="Suspension Upright",
            deadline=ref - timedelta(days=1),
            assignees=[self.engineer],
        )

        # Run 1: SMTP transport fails -> 1 in-app notification + 1 FAILED log
        with (
            patch("django.core.mail.EmailMultiAlternatives.send", side_effect=RuntimeError("SMTP timeout")),
            self.captureOnCommitCallbacks(execute=True),
        ):
            call_command("send_deliverable_alerts", "--date", ref.isoformat(), stdout=StringIO())

        self.assertEqual(
            Notification.objects.filter(
                member=self.engineer,
                kind=Kind.DELIVERABLE_LATE,
                related_entity_id=d_late.id,
            ).count(),
            1,
        )
        failed_log = NotificationLog.objects.get(event_type=Kind.DELIVERABLE_LATE, recipient=self.engineer)
        self.assertEqual(failed_log.status, NotificationLogStatus.FAILED)
        self.assertIn("SMTP timeout", failed_log.error)

        # Run 2: SMTP recovers -> retries email ONLY, still exactly 1 in-app notification!
        out_retry = StringIO()
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_deliverable_alerts", "--date", ref.isoformat(), stdout=out_retry)

        self.assertIn("email_retries=1", out_retry.getvalue())
        self.assertEqual(
            Notification.objects.filter(
                member=self.engineer,
                kind=Kind.DELIVERABLE_LATE,
                related_entity_id=d_late.id,
            ).count(),
            1,
        )
        self.assertEqual(sorted(m.to[0] for m in mail.outbox),
                         sorted([self.engineer.email, self.head.email, self.pm.email]))
        self.assertTrue(all(m.cc == [] for m in mail.outbox))
        self.assertEqual(
            NotificationLog.objects.filter(
                event_type=Kind.DELIVERABLE_LATE,
                recipient=self.engineer,
                status=NotificationLogStatus.SENT,
            ).count(),
            1,
        )

        # Run 3: Already SENT -> completely skipped
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_deliverable_alerts", "--date", ref.isoformat(), stdout=StringIO())
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(Notification.objects.filter(member=self.engineer).count(), 1)

    def test_muted_email_topic_still_creates_single_in_app_alert_and_deduplicates(self):
        ref = date(2026, 12, 20)
        quiet = Member.objects.create_user(
            email="quiet.p6@example.invalid",
            first_name="Quiet",
            last_name="Member",
            muted_email_topics=[EmailTopic.TASKS],
        )
        self._make_deliverable(title="Cooling Duct", deadline=ref + timedelta(days=3), assignees=[quiet])

        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_deliverable_alerts", "--date", ref.isoformat(), stdout=StringIO())
        self.assertEqual(Notification.objects.filter(member=quiet, kind=Kind.DELIVERABLE_REMINDER).count(), 1)
        self.assertEqual(len(mail.outbox), 0)

        # Second run does not duplicate in-app notification or retry suppressed e-mail
        out = StringIO()
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_deliverable_alerts", "--date", ref.isoformat(), stdout=out)
        self.assertIn("skipped_dedupe=1", out.getvalue())
        self.assertEqual(Notification.objects.filter(member=quiet, kind=Kind.DELIVERABLE_REMINDER).count(), 1)

    def test_invalid_date_argument_raises_command_error(self):
        with self.assertRaises(CommandError):
            call_command("send_deliverable_alerts", "--date", "not-a-date", stdout=StringIO())

    def test_notification_log_admin_is_strictly_read_only(self):
        admin_obj = NotificationLogAdmin(NotificationLog, AdminSite())
        request = RequestFactory().get("/admin/communication/notificationlog/")
        request.user = self.pm
        self.assertFalse(admin_obj.has_add_permission(request))
        self.assertFalse(admin_obj.has_change_permission(request))
        self.assertFalse(admin_obj.has_delete_permission(request))
