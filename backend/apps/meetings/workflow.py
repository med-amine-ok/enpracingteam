"""
What happens to a session and its attendance (decision D-013, knowledge base: meetings_design.md §2-4).
The views check who may act and when; these functions change the data and tell the people concerned.
"""

from datetime import timedelta

from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.communication import notify
from apps.members.models import Member, MemberStatus, Membership
from apps.task_management.services import small_jobs

from .models import Attendance, AttendanceStatus, ExcuseStatus, MeetingKind

CHECK_IN_OPENS = timedelta(minutes=15)  # before the start
ON_TIME = timedelta(minutes=10)  # after the start (Ranking System §4)
EXCUSE_DELAY = timedelta(days=7)  # after the end


def has_started(meeting, now=None):
    return (now or timezone.now()) >= meeting.starts_at


def check_in_open(meeting, now):
    return meeting.starts_at - CHECK_IN_OPENS <= now <= meeting.ends_at


def may_ask_excuse(meeting, now):
    return now <= meeting.ends_at + EXCUSE_DELAY


# --- Invitees ---


def invitees(meeting):
    """The active members of the invited unit, of the other invited units and of the units below them (the
    whole team when there is no invited unit), alumni excepted."""
    # A subquery, not "memberships__end_date__isnull": that outer join would let in the accounts without
    # any membership (such as a technical admin).
    active = Membership.objects.filter(end_date__isnull=True)
    if meeting.org_unit_id is not None:
        units = set(meeting.org_unit.descendant_ids())
        if meeting.pk is not None:
            for unit in meeting.invited_units.all():
                units.update(unit.descendant_ids())
        active = active.filter(org_unit_id__in=units)
    return (
        Member.objects.filter(is_active=True, pk__in=active.values("member_id"))
        .exclude(status=MemberStatus.ALUMNI)
        .order_by("pk")
    )


def invite(meeting, members):
    """Invites `members` not invited yet; returns those newly invited."""
    already = set(meeting.attendances.values_list("member_id", flat=True))
    new = [member for member in members if member.pk not in already]
    Attendance.objects.bulk_create(Attendance(meeting=meeting, member=member) for member in new)
    return new


def reinvite(meeting):
    """After the invited units changed (before the start): its people invited, the others no longer —
    unless they already checked in or asked for an excuse."""
    keep = list(invitees(meeting))
    meeting.attendances.exclude(member__in=keep).filter(
        checked_in_at__isnull=True, excuse_status=ExcuseStatus.NONE, status=AttendanceStatus.PENDING
    ).delete()
    return invite(meeting, keep)


# --- Attendance ---


def check_in(attendance, now):
    """« Je suis là »: on time up to 10 minutes after the start, late after."""
    attendance.checked_in_at = now
    on_time = now <= attendance.meeting.starts_at + ON_TIME
    attendance.status = AttendanceStatus.PRESENT if on_time else AttendanceStatus.LATE
    attendance.save(update_fields=["checked_in_at", "status"])


def confirm(meeting, actor, marks, now):
    """The organiser's list: `marks` ({member id: status}) as given; whoever is not marked and did not
    check in is absent. The first confirmation is dated; later ones are corrections."""
    for attendance in meeting.attendances.select_for_update():
        if attendance.member_id in marks:
            status = marks[attendance.member_id]
        elif attendance.status == AttendanceStatus.PENDING:
            status = AttendanceStatus.ABSENT
        else:
            continue
        attendance.status = status
        attendance.marked_by = actor
        attendance.marked_at = now
        attendance.save(update_fields=["status", "marked_by", "marked_at"])
    if meeting.attendance_confirmed_at is None:
        meeting.attendance_confirmed_at = now
        meeting.attendance_confirmed_by = actor
        meeting.save(update_fields=["attendance_confirmed_at", "attendance_confirmed_by", "updated_at"])


# --- Excuses ---


def ask_excuse(attendance, actor, reason, note, now):
    attendance.excuse_status = ExcuseStatus.REQUESTED
    attendance.excuse_reason = reason
    attendance.excuse_note = note
    attendance.excuse_requested_at = now
    attendance.excuse_decided_by = None
    attendance.excuse_decided_at = None
    attendance.excuse_decision_note = ""
    attendance.save()
    notify.excuse_requested(attendance, actor)


def decide_excuse(attendance, actor, accept, note, now):
    attendance.excuse_status = ExcuseStatus.ACCEPTED if accept else ExcuseStatus.REFUSED
    attendance.excuse_decided_by = actor
    attendance.excuse_decided_at = now
    attendance.excuse_decision_note = note
    attendance.save(update_fields=[
        "excuse_status", "excuse_decided_by", "excuse_decided_at", "excuse_decision_note",
    ])
    notify.excuse_decided(attendance, actor)


# --- Actions ---


def check_responsible(meeting, member):
    """A council's actions stay among the people it invites: its title names the member concerned, and whoever is
    given an action is told of it."""
    if meeting.kind != MeetingKind.COUNCIL or member is None or member.pk == meeting.organiser_id:
        return
    if not meeting.attendances.filter(member=member).exists():
        raise ValidationError({"responsible_id": [
            _("Only the people invited to a council, and who runs it, are given its actions.")
        ]})


def action_to_small_job(action, access, data):
    """The action becomes a small job: official at once when `access` heads its department, else a proposal. Its text
    is the description unless another is given. What a council decides about a member never leaves its session."""
    if action.meeting.kind == MeetingKind.COUNCIL:
        raise PermissionDenied(
            _("An action of a council stays in its session: it becomes neither a work order nor a task.")
        )
    if action.work_order_id is not None:
        raise ValidationError({"detail": _("This action is already a small job.")})
    if action.task_id is not None:
        raise ValidationError({"detail": _("This action is already a task.")})
    action.work_order = small_jobs.submit(access, {"description": action.description, **data})
    action.save(update_fields=["work_order"])
    return action.work_order
