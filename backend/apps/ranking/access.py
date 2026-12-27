"""
Option B Strict Club-Wide Confidentiality for Monthly Ranking (`apps.ranking`):

- ONLY System Superusers, Group 6E Ranking Governance roles (`Ranking Admins` / `Ranking Publish Admins`),
  Team Leads (Group 4A), and Assigned Team Managers (Group 4B) may access `/api/ranking/*` or `/api/contributions/*`.
- Everyone else — including Regular Members, Club & Technical Department Heads, Other Team Board Members
  (Group 4C: Chief Engineer, Manufacturing & Workshop Lead, custom board roles), Treasurer, Operations,
  and non-Superuser Club Admins without a Ranking Governance role — receives HTTP 404 Not Found (stealth).
- Team Leads (4A) & Assigned Team Managers (4B) are strictly scoped to their own `TECHNICAL_TEAM` subtree
  (FS <-> MATE ROV isolated; never Club departments or `executive-bureau`).
- Separation of Duties: nobody assesses themselves or validates their own contribution points.
"""

from apps.members.authorization import access_context_for
from apps.members.models import Membership


class RankingAccess:
    def __init__(self, request):
        self.ctx = access_context_for(request)
        self.viewer = self.ctx.user
        self._scoped_members = None

    def is_viewer(self, member_id):
        return self.ctx.is_authenticated and member_id == self.viewer.pk

    @property
    def can_access_module(self) -> bool:
        """Option B gate: False -> caller receives generic 404 Not Found on ALL ranking/contribution routes."""
        return self.ctx.can_access_monthly_ranking

    def sees_team(self) -> bool:
        """Global visibility across all teams: Superuser or Ranking Admins (Group 6E) ONLY."""
        return self.ctx.is_superuser or self.ctx.ranking_governance.is_admin

    def can_publish(self) -> bool:
        """Superuser, Ranking Publish Admin (6E), or Team Manager (4B, scoped to own team)."""
        return self.ctx.can_publish_monthly_ranking

    def led_member_ids(self) -> set[int]:
        """Members strictly inside the caller's authorized technical team ranking subtree (Group 4A/4B).
        Never includes `executive-bureau` or rival teams."""
        if self._scoped_members is None:
            units = self.ctx.ranking_team_unit_ids
            self._scoped_members = set(
                Membership.objects.filter(
                    end_date__isnull=True, org_unit_id__in=units, org_unit__is_active=True
                ).values_list("member_id", flat=True)
            ) if units else set()
        return self._scoped_members

    def sees_a_team(self) -> bool:
        return self.can_access_module and (self.sees_team() or bool(self.led_member_ids()))

    def scope(self):
        """None: everyone (Superuser / Ranking Admin); else member IDs strictly inside caller's technical team."""
        if not self.can_access_module:
            return set()
        return None if self.sees_team() else self.led_member_ids()

    def can_assess(self, member) -> bool:
        if not self.can_access_module or self.is_viewer(member.pk):
            return False
        return self.sees_team() or member.pk in self.led_member_ids()

    def can_see(self, member) -> bool:
        if not self.can_access_module:
            return False
        return self.is_viewer(member.pk) or self.sees_team() or member.pk in self.led_member_ids()

    def sees_contribution(self, point) -> bool:
        if not self.can_access_module:
            return False
        return (
            self.sees_team()
            or self.is_viewer(point.member_id)
            or self.is_viewer(point.proposed_by_id)
            or self.can_assess(point.member)
        )


def ranking_access_for(request):
    access = getattr(request, "_ranking_access", None)
    if access is None:
        access = RankingAccess(request)
        request._ranking_access = access
    return access
