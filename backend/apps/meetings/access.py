"""
Who may do what with the sessions (decision D-013 + Global RBAC Hardening):

- System Administrators see, schedule, edit, cancel, run, and decide excuses for ALL sessions club-wide.
- Auto-synced `executive-bureau-member` grants ZERO meeting privileges (SEC-C03 fix: prevents
  every department head and team board member from seeing Disciplinary Councils and private medical excuses).
- Club Dept Heads, Technical Dept Heads, and Team Board Members schedule, edit, cancel, and run
  sessions strictly scoped to their own `operational_led_unit_ids` (never rival teams or foreign Councils).
- Team Managers (Group 4B, `RoleCapability.MEETINGS_DECIDE_EXCUSES`) decide excuses strictly for
  sessions belonging to their own technical team subtree (never themselves, never other teams or Club).
- Invited members see their sessions, check in, and request excuses. Private `excuse_reason` and
  `excuse_note` are visible ONLY to the member themselves and authorized excuse deciders!
"""

from django.db.models import Q

from apps.members.access import BUREAU_MEMBER_ROLE, BUREAU_UNIT, TEAM_MANAGER_ROLE, bureau_positions
from apps.members.authorization import access_context_for
from apps.members.models import Membership, RoleCapability
from apps.projects.access import work_access_for

from .models import Attendance, MeetingKind


def team_managers(prefix=""):
    """Active memberships holding `meetings.decide_excuses` (e.g. Team Managers)."""
    return Q(**{f"{prefix}end_date__isnull": True, f"{prefix}org_unit__is_active": True}) & (
        Q(**{f"{prefix}role__capabilities__contains": [RoleCapability.MEETINGS_DECIDE_EXCUSES]})
        | Q(**{f"{prefix}role__code": TEAM_MANAGER_ROLE})
    )


class MeetingAccess:
    """Per-request answers about the sessions, backed by centralized `AccessContext`."""

    def __init__(self, request):
        self.ctx = access_context_for(request)
        self.work = work_access_for(request)
        self.viewer = self.ctx.user
        self.is_admin = self.ctx.is_system_admin
        self._position = None

    @property
    def is_bureau(self) -> bool:
        """SEC-C03 fix: True ONLY for explicit Executive Bureau officer positions (never auto-synced
        `executive-bureau-member`, never general Team Board)."""
        return self.has_bureau_position

    @property
    def is_team_manager(self) -> bool:
        """True if user holds `meetings.decide_excuses` (e.g. Team Manager 4B on their technical team)."""
        return bool(self.ctx.excuse_decision_team_unit_ids)

    @property
    def has_bureau_position(self) -> bool:
        """Explicit Executive Bureau officer seat (e.g. Treasurer), never auto-synced `executive-bureau-member`."""
        if self._position is None:
            self._position = bool(
                self.ctx.is_authenticated
                and (
                    self.ctx.has_explicit_capability(RoleCapability.GOVERNANCE_BUREAU_POSITION)
                    or Membership.objects.filter(bureau_positions(), member=self.viewer).exists()
                )
            )
        return self._position

    def is_viewer(self, member_id):
        return self.ctx.is_authenticated and member_id == self.viewer.pk

    # --- Sessions ---

    @property
    def schedulable_unit_ids(self) -> set[int]:
        """OrgUnits for which the viewer may schedule/manage sessions (System Admin = all)."""
        return self.ctx.operational_led_unit_ids

    def can_schedule(self) -> bool:
        return self.is_admin or self.ctx.is_explicit_bureau_officer or bool(self.schedulable_unit_ids)

    def can_schedule_for(self, org_unit_id: int | None, invited_unit_ids: list[int] | None = None) -> bool:
        from apps.members.models import OrgUnit, OrgUnitType

        if self.is_admin or self.ctx.is_explicit_bureau_officer:
            return True
        allowed = self.schedulable_unit_ids
        if not allowed:
            return False
        if org_unit_id is None:
            return False  # Whole-club sessions require System Admin
        if org_unit_id not in allowed:
            return False
        if invited_unit_ids:
            # Primary unit is led by the caller; additional cross-department invited units are permitted
            # as long as they are active operational units (never Club ROOT or Governing Bodies).
            forbidden = OrgUnit.objects.filter(
                pk__in=invited_unit_ids,
                type__in=(OrgUnitType.ROOT, OrgUnitType.GOVERNING_BODY),
            ).exists()
            if forbidden:
                return False
        return True

    def sees_all(self) -> bool:
        """System Administrators and explicit Executive Bureau officers (never auto-synced bureau)."""
        return self.is_admin or self.ctx.is_explicit_bureau_officer

    def can_manage_meeting(self, meeting) -> bool:
        if self.is_admin or self.ctx.is_explicit_bureau_officer:
            return True
        if meeting.kind == MeetingKind.COUNCIL:
            # Disciplinary councils are never editable/cancellable by non-admin department heads.
            return False
        if meeting.org_unit_id is not None and meeting.org_unit_id in self.schedulable_unit_ids:
            return True
        return False

    def visible(self, meetings):
        if self.sees_all():
            return meetings
        invited = Attendance.objects.filter(member=self.viewer).values("meeting_id")
        q = Q(pk__in=invited) | Q(organiser=self.viewer)
        if self.schedulable_unit_ids:
            # Non-admin leaders see non-council sessions of their own managed units too.
            q |= Q(org_unit_id__in=self.schedulable_unit_ids) & ~Q(kind=MeetingKind.COUNCIL)
        return meetings.filter(q)

    def can_run(self, meeting) -> bool:
        """Invitees, attendance, minutes, decisions and actions."""
        return self.is_admin or self.is_viewer(meeting.organiser_id)

    def sees_everyone(self, meeting) -> bool:
        return self.can_run(meeting)

    # --- Excuses ---

    def can_decide_excuses(self) -> bool:
        return self.is_admin or bool(self.ctx.excuse_decision_team_unit_ids)

    def can_decide(self, attendance) -> bool:
        """System Admins decide club-wide; Team Managers (4B) decide strictly within their own technical team;
        nobody ever decides their own excuse."""
        if self.is_viewer(attendance.member_id):
            return False
        if self.is_admin:
            return True
        team_units = self.ctx.excuse_decision_team_unit_ids
        if not team_units:
            return False
        meeting = attendance.meeting
        if meeting.org_unit_id is not None and meeting.org_unit_id in team_units:
            return True
        return Membership.objects.filter(
            member_id=attendance.member_id, end_date__isnull=True, org_unit_id__in=team_units
        ).exists()

    def sees_private_excuse(self, attendance) -> bool:
        """SEC-C03 privacy guard: medical/family excuse reasons & notes are visible ONLY to
        the member themselves and authorized excuse deciders (never regular meeting organisers)."""
        return self.is_viewer(attendance.member_id) or self.can_decide(attendance)

    # --- Actions ---

    def can_tick(self, action) -> bool:
        return self.is_viewer(action.responsible_id) or self.can_run(action.meeting)

    # --- Presence ---

    def sees_presence_of(self, member_id) -> bool:
        return self.is_viewer(member_id) or self.sees_all()


def meeting_access_for(request):
    """MeetingAccess cached on the request object (one per request)."""
    access = getattr(request, "_meeting_access", None)
    if access is None:
        access = MeetingAccess(request)
        request._meeting_access = access
    return access
