import shutil
import smtplib
import tempfile
from datetime import datetime, time, timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core import mail
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase
from django.utils import timezone, translation
from django.utils.translation import gettext as _
from rest_framework.test import APITestCase

from apps.members.models import Member, MemberRoleType, Membership, Role, RoleScope
from apps.projects.work_fixtures import build_team, person
from apps.subsystems.models import SubsystemStepProgress
from apps.task_management.tests.fixtures import official_deliverable

from .models import Notification, NotificationKind as Kind


def notified(kind):
    """Who received a notification of this kind, by first name."""
    return sorted(Notification.objects.filter(kind=kind).values_list("member__first_name", flat=True))


class NotificationEventsTests(APITestCase):
    """What the team is told about, and who (knowledge base: PROJECTS/ERP/notifications_design.md):
    never the person who acted, only active accounts; e-mails for awaited validations. The work orders have
    their own tests (apps/task_management/tests/test_notifications.py)."""

    @classmethod
    def setUpTestData(cls):
        cls.t = build_team()

    def act(self, member, method, path, body=None):
        self.client.force_authenticate(member)
        # The e-mails leave once the change is saved (on commit): run those callbacks here.
        with self.captureOnCommitCallbacks(execute=True):
            response = getattr(self.client, method)(path, body or {}, format="json")
        self.assertLess(response.status_code, 300, response.content)
        return response

    def tick(self, member, subsystem, order, done=True):
        step = self.t.steps[order]
        self.act(member, "patch", f"/api/subsystems/{subsystem.id}/steps/{step.id}/", {"is_complete": done})

    def done_before(self, subsystem, *orders):
        for order in orders:
            SubsystemStepProgress.objects.create(
                subsystem=subsystem, lifecycle_step=self.t.steps[order], is_complete=True, completed_at=timezone.now()
            )

    def test_the_unit_leaders_are_asked_to_validate_once_the_steps_before_are_done(self):
        t = self.t
        self.done_before(t.battery, 1)
        self.tick(t.engineer, t.battery, 3)  # step 2 still to do: too early
        self.assertEqual(notified(Kind.VALIDATION_REQUESTED), [])

        self.tick(t.engineer, t.battery, 2)
        self.assertEqual(notified(Kind.VALIDATION_REQUESTED), ["Lead"])  # leads Electronics
        request = Notification.objects.get(kind=Kind.VALIDATION_REQUESTED)
        self.assertEqual(request.related_entity_type, "subsystem")
        self.assertEqual(
            request.data,
            {"subsystem": "Battery", "project": "EV Test", "project_id": t.ev.id, "step": "Validation par le chef"},
        )
        self.assertEqual([message.to for message in mail.outbox], [[t.lead.email]])
        self.assertIn(f"http://localhost:3000/fr/projects/{t.ev.id}?tab=subsystems", mail.outbox[0].body)

    def test_the_awaited_step_is_named_in_the_leader_language(self):
        # Saved as typed ("Validation par le chef", a standard step), named in the reader's language.
        t = self.t
        Member.objects.filter(pk=t.lead.pk).update(language="en")
        self.done_before(t.battery, 1, 2)
        self.tick(t.engineer, t.battery, 3)
        self.assertIn("before “Validation by the head” are done", mail.outbox[0].body)

    def test_without_a_leader_in_its_unit_the_request_goes_to_the_unit_above(self):
        t = self.t
        team_lead = person("teamlead")
        role = Role.objects.create(
            code="t-team-lead", name="Team Lead", role_type=MemberRoleType.HEAD_OF_DEPARTMENT, scope=RoleScope.TECHNICAL,
            is_leadership=True,
        )
        Membership.objects.create(member=team_lead, org_unit=t.fs_team, role=role)
        self.done_before(t.engine, 1, 2)
        self.tick(t.admin, t.engine, 3)  # nobody leads Aerodynamics
        self.assertEqual(notified(Kind.VALIDATION_REQUESTED), ["Teamlead"])

    def test_a_signed_validation_is_told_to_the_subsystem_and_the_project_manager(self):
        t = self.t
        self.done_before(t.battery, 1, 2, 3)
        self.tick(t.lead, t.battery, 4)
        self.assertEqual(notified(Kind.VALIDATION_SIGNED), ["Engineer", "Manager"])

    def test_inactive_accounts_are_not_told(self):
        t = self.t
        Member.objects.filter(pk=t.engineer.pk).update(is_active=False)
        self.done_before(t.battery, 1, 2, 3)
        self.tick(t.lead, t.battery, 4)
        self.assertEqual(notified(Kind.VALIDATION_SIGNED), ["Manager"])

    def test_each_person_gets_the_e_mail_in_their_language(self):
        t = self.t
        Member.objects.filter(pk=t.lead.pk).update(language="ar")
        self.done_before(t.battery, 1, 2)
        self.tick(t.engineer, t.battery, 3)
        with translation.override("ar"):
            subject = _("Validation awaited: %(subsystem)s") % {"subsystem": "Battery"}
        self.assertNotIn("Validation awaited", subject)  # translated
        self.assertEqual(mail.outbox[0].subject, subject)
        self.assertIn("http://localhost:3000/ar/projects/", mail.outbox[0].body)


class DailyRemindersTests(TestCase):
    """manage.py send_deadline_reminders, once a day: sessions, loans, ranking, volunteering and sponsors (each tested in its
    app). The deliverables have their own command: nothing about work here, so nobody is told twice."""

    def test_the_five_reminders_run_and_the_work_is_left_to_the_deliverable_alerts(self):
        t = build_team()
        today = timezone.localdate()
        official_deliverable(t.ev, t.electronics, "Late", people=[t.engineer], original_deadline=today - timedelta(days=2))
        module = "apps.communication.management.commands.send_deadline_reminders"
        names = ("meeting_reminders", "loan_reminders", "ranking_reminders", "volunteering_reminders", "sponsor_reminders")
        out = StringIO()
        with (
            patch(f"{module}.{names[0]}", return_value=1), patch(f"{module}.{names[1]}", return_value=2),
            patch(f"{module}.{names[2]}", return_value=3), patch(f"{module}.{names[3]}", return_value=4),
            patch(f"{module}.{names[4]}", return_value=5),
        ):
            call_command("send_deadline_reminders", stdout=out)
        self.assertEqual(
            out.getvalue().strip(),
            "Session reminders: 1. Loan reminders: 2. Ranking reminders: 3. Volunteering reminders: 4. "
            "Sponsor reminders: 5.",
        )
        self.assertFalse(Notification.objects.exists())
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_deliverable_alerts", stdout=StringIO())
        self.assertIn("Engineer", notified(Kind.DELIVERABLE_LATE))


class NotificationApiTests(APITestCase):
    """/api/notifications/: each member sees and marks only their own."""

    @classmethod
    def setUpTestData(cls):
        cls.t = build_team()
        work = official_deliverable(cls.t.ev, cls.t.electronics, "Wire the BMS")
        data = {"title": "Wire the BMS", "project": "EV Test"}
        cls.older = Notification.objects.create(
            member=cls.t.engineer, kind=Kind.WORK_EVENT, actor=cls.t.teammate,
            data={**data, "event": "deliverable_validated"}, related_entity_type="deliverable", related_entity_id=work.id,
        )
        cls.newer = Notification.objects.create(
            member=cls.t.engineer, kind=Kind.WORK_EVENT, actor=cls.t.manager,
            data={**data, "event": "deliverable_commented", "excerpt": "Hi"},
            related_entity_type="deliverable", related_entity_id=work.id,
        )
        cls.others = Notification.objects.create(member=cls.t.teammate, kind=Kind.MESSAGE, message="Welcome!")
        cls.work = work

    def test_needs_login(self):
        self.assertEqual(self.client.get("/api/notifications/").status_code, 401)

    def test_members_see_their_own_newest_first(self):
        self.client.force_authenticate(self.t.engineer)
        results = self.client.get("/api/notifications/").json()["results"]
        self.assertEqual([row["id"] for row in results], [self.newer.id, self.older.id])
        self.assertEqual(
            results[0],
            {
                "id": self.newer.id, "kind": "work_event", "message": "",
                "actor": {"id": self.t.manager.id, "first_name": "Manager", "last_name": "Test"},
                "data": {"title": "Wire the BMS", "project": "EV Test", "event": "deliverable_commented", "excerpt": "Hi"},
                "target": {"type": "deliverable", "id": self.work.id},
                "is_read": False, "created_at": results[0]["created_at"],
            },
        )
        self.client.force_authenticate(self.t.teammate)
        only = self.client.get("/api/notifications/").json()["results"]
        self.assertEqual([(row["kind"], row["message"], row["target"]) for row in only], [("message", "Welcome!", None)])

    def test_a_standard_step_is_named_in_the_reader_language(self):
        data = {"subsystem": "Battery", "project": "EV Test", "project_id": self.t.ev.id}
        signed = Notification.objects.create(
            member=self.t.engineer, kind=Kind.VALIDATION_SIGNED, actor=self.t.lead,
            data={**data, "step": "Validation par le chef"},
            related_entity_type="subsystem", related_entity_id=self.t.battery.id,
        )
        custom = Notification.objects.create(
            member=self.t.engineer, kind=Kind.VALIDATION_SIGNED, actor=self.t.lead,
            data={**data, "step": "Revue sécurité"},  # a step added by the team: as typed
            related_entity_type="subsystem", related_entity_id=self.t.battery.id,
        )
        self.client.force_authenticate(self.t.engineer)
        results = self.client.get("/api/notifications/", HTTP_ACCEPT_LANGUAGE="en").json()["results"]
        data_of = {row["id"]: row["data"] for row in results}
        self.assertEqual(data_of[signed.id]["step"], "Validation by the head")
        self.assertEqual(data_of[custom.id]["step"], "Revue sécurité")
        self.assertNotIn("step", data_of[self.newer.id])  # the other kinds have none

    def test_unread_count_and_marking_as_read(self):
        self.client.force_authenticate(self.t.engineer)
        self.assertEqual(self.client.get("/api/notifications/unread-count/").json(), {"count": 2})

        response = self.client.post(f"/api/notifications/{self.older.id}/read/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_read"])
        self.assertEqual(self.client.get("/api/notifications/unread-count/").json(), {"count": 1})
        self.assertEqual(
            [row["id"] for row in self.client.get("/api/notifications/?unread=true").json()["results"]], [self.newer.id]
        )
        # Someone else's: as if it did not exist.
        self.assertEqual(self.client.post(f"/api/notifications/{self.others.id}/read/").status_code, 404)

        self.assertEqual(self.client.post("/api/notifications/read-all/").json(), {"count": 1})
        self.assertEqual(self.client.get("/api/notifications/unread-count/").json(), {"count": 0})
        self.others.refresh_from_db()
        self.assertFalse(self.others.is_read)


class SchedulerTests(SimpleTestCase):
    """manage.py run_scheduler, on the server (docker-compose.prod.yml): the daily jobs, in club time."""

    def at(self, day, hour, minute=0):
        return timezone.make_aware(datetime(2026, 10, day, hour, minute))  # Africa/Algiers, no DST

    def test_the_next_run_is_today_or_tomorrow_at_the_given_time(self):
        from apps.communication.management.commands.run_scheduler import next_run

        seven = time(7, 0)
        self.assertEqual(next_run(self.at(20, 6, 59), seven), self.at(20, 7))
        self.assertEqual(next_run(self.at(20, 7), seven), self.at(21, 7))  # just done: tomorrow
        self.assertEqual(next_run(self.at(20, 23, 30), seven), self.at(21, 7))

    def test_the_next_job_is_the_soonest(self):
        from apps.communication.management.commands.run_scheduler import next_job

        jobs = [(time(7, 0), "send_deadline_reminders"), (time(3, 0), "other")]
        self.assertEqual(next_job(self.at(20, 5), jobs), (self.at(20, 7), "send_deadline_reminders"))
        self.assertEqual(next_job(self.at(20, 8), jobs), (self.at(21, 3), "other"))

    def test_it_waits_then_runs_the_reminders_and_survives_a_failure(self):
        from apps.communication.management.commands import run_scheduler

        class Stop(Exception):
            pass

        waits = []

        def sleep(seconds):
            waits.append(seconds)
            if len(waits) == 3:
                raise Stop

        out, err = StringIO(), StringIO()
        with (
            patch.object(run_scheduler.clock, "sleep", side_effect=sleep),
            patch.object(
                run_scheduler,
                "call_command",
                side_effect=[None, None, RuntimeError("SMTP down"), None],
            ) as run,
            patch.object(run_scheduler.timezone, "now", return_value=self.at(20, 6, 30)),
            self.assertRaises(Stop),
        ):
            call_command("run_scheduler", stdout=out, stderr=err)
        self.assertEqual(waits[0], 30 * 60)  # 06:30 -> 07:00
        self.assertEqual(
            [c.args[0] for c in run.call_args_list],
            ["send_deadline_reminders", "send_deliverable_alerts"] * 2,
        )
        self.assertIn(
            "Next: send_deadline_reminders, send_deliverable_alerts at 2026-10-20 07:00",
            out.getvalue(),
        )
        self.assertIn("send_deadline_reminders failed: SMTP down", err.getvalue())  # and it goes on

    def test_sunday_runs_both_reminders_and_weekly_report_at_0700(self):
        from apps.communication.management.commands import run_scheduler

        sunday_morning = self.at(25, 6, 30)  # 2026-10-25 is a Sunday
        moment, names = run_scheduler.next_jobs(sunday_morning)
        self.assertEqual(moment, self.at(25, 7))
        self.assertEqual(names, ["send_deadline_reminders", "send_deliverable_alerts", "send_weekly_report"])

        class Stop(Exception):
            pass

        calls = 0

        def sleep(_seconds):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise Stop

        out, err = StringIO(), StringIO()
        with (
            patch.object(run_scheduler.clock, "sleep", side_effect=sleep),
            patch.object(run_scheduler, "call_command", side_effect=[RuntimeError("fail1"), None, None]) as run,
            patch.object(run_scheduler.timezone, "now", return_value=sunday_morning),
            self.assertRaises(Stop),
        ):
            call_command("run_scheduler", stdout=out, stderr=err)
        self.assertEqual(
            [c.args[0] for c in run.call_args_list],
            ["send_deadline_reminders", "send_deliverable_alerts", "send_weekly_report"],
        )
        self.assertIn("send_deadline_reminders failed: fail1", err.getvalue())

    def test_meeting_scheduled_respects_sessions_email_mute(self):
        from apps.communication.emails import wants_email
        from apps.communication.models import NotificationKind as Kind
        from apps.members.models import EmailTopic, Member

        member = Member(email="m@g.enp.edu.dz", muted_email_topics=[EmailTopic.SESSIONS])
        self.assertFalse(wants_email(member, Kind.MEETING_SCHEDULED))
        member.muted_email_topics = []
        self.assertTrue(wants_email(member, Kind.MEETING_SCHEDULED))


class MailBackendTests(SimpleTestCase):
    """The real e-mails (SMTP) never go to addresses that can receive none, such as the demo's fictitious
    people (@example.invalid): those are printed in the server's console instead, so they can still
    sign in for a demonstration, as on a PC without e-mails."""

    def send(self, *recipients):
        from django.core.mail import EmailMessage, get_connection

        from apps.communication.mail import SMTPBackend

        out = StringIO()
        sent_by_smtp = []
        with patch("django.core.mail.backends.smtp.EmailBackend.send_messages", side_effect=lambda messages: sent_by_smtp.extend(messages) or len(messages)):
            connection = get_connection("apps.communication.mail.SMTPBackend", stream=out)
            self.assertIsInstance(connection, SMTPBackend)
            message = EmailMessage("Your login code", "123456", "erp@example.org", list(recipients), connection=connection)
            self.assertEqual(message.send(), 1)
        return sent_by_smtp, out.getvalue()

    def test_a_real_address_goes_through_smtp(self):
        sent, printed = self.send("member@g.enp.edu.dz")
        self.assertEqual([m.to for m in sent], [["member@g.enp.edu.dz"]])
        self.assertEqual(printed, "")

    def test_a_fictitious_address_is_printed_not_sent(self):
        sent, printed = self.send("lina.demo@example.invalid")
        self.assertEqual(sent, [])
        self.assertIn("To: lina.demo@example.invalid", printed)
        self.assertIn("123456", printed)

    def test_both_kinds_in_one_message_are_split(self):
        sent, printed = self.send("member@g.enp.edu.dz", "demo@example.invalid")
        self.assertEqual([m.to for m in sent], [["member@g.enp.edu.dz"]])
        self.assertIn("To: demo@example.invalid", printed)
        self.assertNotIn("member@g.enp.edu.dz", printed)

    def test_the_addresses_that_can_receive_nothing(self):
        from apps.communication.mail import deliverable

        for address in ["a@example.invalid", "b@demo.test", "c@example.com", "d@EXAMPLE.ORG", "e@localhost"]:
            self.assertFalse(deliverable(address), address)
        for address in ["member@g.enp.edu.dz", "club@gmail.com"]:
            self.assertTrue(deliverable(address), address)


class SetupEmailTests(SimpleTestCase):
    """manage.py setup_email, run by the script set_email.ps1: real e-mails from a Google account. The
    address and its app password are saved in the settings file only once a test e-mail went out with
    them; the password is typed hidden and never printed."""

    BEFORE = (
        "DEBUG=True\r\n"
        "EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend\r\n"
        "EMAIL_HOST=\r\n"
        "EMAIL_HOST_PASSWORD=\r\n"
        "# kept as it is\r\n"
        "REDIS_URL=redis://localhost:6379/0\r\n"
    )

    def setUp(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        self.env_file = folder / ".env"
        self.env_file.write_bytes(self.BEFORE.encode())

    def run_setup(self, *args, typed=("club@school.example", "abcd efgh ijkl mnop"), refused=None):
        """Runs the command, `typed` being the address and the app password typed in, and `refused` the
        error of the mail server. Returns the e-mails sent (with their connection), what was printed,
        and the error that stopped the command, if any."""
        from django.core.mail.backends import smtp

        sent = []

        def send_messages(connection, messages):
            if refused:
                raise refused
            sent.extend((connection, message) for message in messages)
            return len(messages)

        out, error = StringIO(), None
        with (
            patch("builtins.input", return_value=typed[0]),
            patch("getpass.getpass", return_value=typed[1]),
            patch.object(smtp.EmailBackend, "send_messages", autospec=True, side_effect=send_messages),
        ):
            try:
                call_command("setup_email", *args, env_file=str(self.env_file), stdout=out)
            except CommandError as stopped:
                error = str(stopped)
        return sent, out.getvalue(), error

    def saved(self):
        from apps.communication.management.commands.setup_email import read_values

        return read_values(self.env_file.read_bytes().decode())

    def test_the_account_is_saved_once_the_test_email_went_out(self):
        sent, printed, error = self.run_setup()
        self.assertIsNone(error)
        [(connection, message)] = sent
        self.assertEqual((connection.host, connection.port, connection.use_tls), ("smtp.gmail.com", 587, True))
        self.assertEqual((connection.username, connection.password), ("club@school.example", "abcdefghijklmnop"))
        self.assertEqual(message.to, ["club@school.example"])
        self.assertEqual(message.from_email, "ENP Racing Team ERP <club@school.example>")
        self.assertEqual(
            {key: value for key, value in self.saved().items() if key.startswith(("EMAIL_", "DEFAULT_FROM"))},
            {
                "EMAIL_BACKEND": "apps.communication.mail.SMTPBackend",
                "EMAIL_HOST": "smtp.gmail.com",
                "EMAIL_PORT": "587",
                "EMAIL_USE_TLS": "True",
                "EMAIL_HOST_USER": "club@school.example",
                "EMAIL_HOST_PASSWORD": "abcdefghijklmnop",
                "DEFAULT_FROM_EMAIL": "ENP Racing Team ERP <club@school.example>",
            },
        )
        text = self.env_file.read_bytes().decode()
        self.assertTrue(text.startswith("DEBUG=True\r\nEMAIL_BACKEND=apps.communication.mail.SMTPBackend\r\n"))
        self.assertIn("\r\n# kept as it is\r\nREDIS_URL=redis://localhost:6379/0\r\n", text)
        self.assertNotIn("\n", text.replace("\r\n", ""))  # Windows line endings everywhere, as before
        self.assertIn("Now: no real e-mail", printed)
        self.assertIn("Real e-mails are on, sent from club@school.example", printed)
        self.assertNotIn("abcdefghijklmnop", printed)  # the password is never shown
        self.assertNotIn("abcd efgh", printed)

    def test_nothing_is_saved_when_google_refuses_the_password(self):
        refused = smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")
        sent, printed, error = self.run_setup(refused=refused)
        self.assertIn("Google refused this address or this app password", error)
        self.assertIn("nothing was changed", error)
        self.assertEqual(self.env_file.read_bytes(), self.BEFORE.encode())

    def test_nothing_is_saved_when_gmail_cannot_be_reached(self):
        sent, printed, error = self.run_setup(refused=TimeoutError("timed out"))
        self.assertIn("The test e-mail could not be sent (TimeoutError: timed out)", error)
        self.assertIn("nothing was changed", error)
        self.assertEqual(self.env_file.read_bytes(), self.BEFORE.encode())

    def test_what_is_not_an_address_or_an_app_password_is_refused_before_any_e_mail(self):
        for typed in [
            ("club@school.example", "MyUsualPassword1"),  # the password of the account itself: never
            ("club@school.example", ""),
            ("not an address", "abcd efgh ijkl mnop"),
            ("", "abcd efgh ijkl mnop"),
        ]:
            sent, printed, error = self.run_setup(typed=typed)
            self.assertEqual(sent, [], typed)
            self.assertIn("nothing was changed", error, typed)
            self.assertNotIn("MyUsualPassword1", printed + error)
        self.assertEqual(self.env_file.read_bytes(), self.BEFORE.encode())

    def test_enter_keeps_the_saved_address(self):
        self.run_setup()
        sent, printed, error = self.run_setup(typed=("", "mnop ijkl efgh abcd"))
        self.assertIsNone(error)
        self.assertEqual(sent[0][1].to, ["club@school.example"])
        self.assertEqual(self.saved()["EMAIL_HOST_PASSWORD"], "mnopijklefghabcd")
        self.assertIn("Now: real e-mails, sent from club@school.example", printed)

    def test_off_prints_the_codes_again_and_keeps_the_account(self):
        self.run_setup()
        sent, printed, error = self.run_setup("--off")
        self.assertIsNone(error)
        self.assertEqual(sent, [])
        saved = self.saved()
        self.assertEqual(saved["EMAIL_BACKEND"], "django.core.mail.backends.console.EmailBackend")
        self.assertEqual((saved["EMAIL_HOST_USER"], saved["EMAIL_HOST_PASSWORD"]), ("club@school.example", "abcdefghijklmnop"))
        self.assertIn("Real e-mails are off", printed)

    def test_on_tests_the_saved_account_again(self):
        self.run_setup()
        self.run_setup("--off")
        sent, printed, error = self.run_setup("--on", refused=TimeoutError("timed out"))
        self.assertIn("nothing was changed", error)
        self.assertEqual(self.saved()["EMAIL_BACKEND"], "django.core.mail.backends.console.EmailBackend")

        sent, printed, error = self.run_setup("--on", typed=("", ""))  # nothing is asked
        self.assertIsNone(error)
        [(connection, message)] = sent
        self.assertEqual((connection.username, connection.password), ("club@school.example", "abcdefghijklmnop"))
        self.assertEqual(self.saved()["EMAIL_BACKEND"], "apps.communication.mail.SMTPBackend")

    def test_on_needs_a_saved_account(self):
        sent, printed, error = self.run_setup("--on")
        self.assertIn("No account is saved yet", error)
        self.assertEqual(sent, [])
        self.assertEqual(self.env_file.read_bytes(), self.BEFORE.encode())

    def test_a_key_written_twice_is_changed_everywhere_and_a_file_keeps_its_line_endings(self):
        from apps.communication.management.commands.setup_email import with_values

        text = "A=1\nEMAIL_HOST=old\nB=2\nEMAIL_HOST=older"
        self.assertEqual(with_values(text, {"EMAIL_HOST": "new", "C": "3"}), "A=1\nEMAIL_HOST=new\nB=2\nEMAIL_HOST=new\nC=3\n")
