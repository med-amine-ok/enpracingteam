"""
Who may do what with goals, trainings, volunteering and member sheets (decision D-019 + Global RBAC Hardening):

- System Administrators (`sees_all()`) see and follow every member club-wide.
- Decision 1 + SEC-C03: Auto-synced `executive-bureau-member` and `team-manager` NEVER grant club-wide `sees_all()`.
  Instead, Club Dept Heads, Technical Dept Heads, and Team Board Members (including Team Lead & Team Manager)
  follow members strictly within their own `operational_led_unit_ids` (own dept or own TECHNICAL_TEAM subtree).
- Regular Members see their own sheet, update their own goal progress, wish/withdraw trainings, and organise volunteering.
- Option B confidentiality: `can_see_ranking_on_sheet(member)` is True ONLY for Superusers, Group 6E Ranking Governance,
  and Team Lead (4A) / Team Manager (4B) viewing a member of their own technical team.
"""

from apps.members.authorization import access_context_for
from apps.members.models import Membership


class EngagementAccess:
    def __init__(self, request):
        self.ctx = access_context_for(request)
        self.viewer = self.ctx.user
        self.is_admin = self.ctx.is_system_admin
        self._led = None

    def is_viewer(self, member_id):
        return self.ctx.is_authenticated and member_id == self.viewer.pk

    def sees_all(self):
        """Club-wide engagement authority: System Administrators ONLY."""
        return self.is_admin

    def led_member_ids(self):
        """Active members of the units the viewer operationally leads."""
        if self._led is None:
            led = self.ctx.operational_led_unit_ids if self.ctx.is_authenticated else set()
            self._led = set(
                Membership.objects.filter(
                    end_date__isnull=True, org_unit_id__in=led, member__is_active=True
                ).values_list("member_id", flat=True)
            ) if led else set()
        return self._led

    def follows(self, member_id):
        """Heads them: sets their goals, plans their trainings (never one's own)."""
        return not self.is_viewer(member_id) and (self.sees_all() or member_id in self.led_member_ids())

    def leads_anyone(self):
        return self.sees_all() or bool(self.led_member_ids() - {self.viewer.pk})

    def sees_sheet(self, member):
        return self.is_viewer(member.pk) or self.follows(member.pk)

    def can_see_ranking_on_sheet(self, member) -> bool:
        """Option B: Ranking & contribution points on a member sheet are ONLY visible to
        Superusers, Ranking Governance (6E), or Team Lead (4A) / Team Manager (4B) of that member's team."""
        if not self.ctx.can_access_ranking:
            return False
        if self.ctx.is_superuser or self.ctx.ranking_governance.any:
            return True
        team_units = self.ctx.ranking_team_unit_ids
        if not team_units:
            return False
        return Membership.objects.filter(
            member_id=member.pk, end_date__isnull=True, org_unit_id__in=team_units
        ).exists()

    def validates(self, activity):
        # Never one's own: neither as organiser nor as a participant (their own month would count as covered).
        if self.is_viewer(activity.organiser_id) or (
            self.ctx.is_authenticated and activity.pk is not None
            and activity.participants.filter(pk=self.viewer.pk).exists()
        ):
            return False
        return self.sees_all() or activity.organiser_id in self.led_member_ids()

    def sees_activity(self, activity):
        if self.sees_all() or self.is_viewer(activity.organiser_id) or activity.organiser_id in self.led_member_ids():
            return True
        participants = {member.pk for member in activity.participants.all()}
        return self.viewer.pk in participants or bool(participants & self.led_member_ids())


def engagement_access_for(request):
    access = getattr(request, "_engagement_access", None)
    if access is None:
        access = EngagementAccess(request)
        request._engagement_access = access
    return access
