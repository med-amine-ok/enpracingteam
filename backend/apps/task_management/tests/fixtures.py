"""A small team for the work module's tests (built on apps/projects/work_fixtures.build_team):

Electronics (Head `lead`; `engineer`, `engineer2` work there), Aerodynamics (Head `aero_lead`; `teammate`),
`admin` a superuser, `club_admin` a non-ranking club admin (`Admins` group only), `outsider` nobody's Head,
`scorer` a member holding the 3 dedicated Ranking groups. One current season.

`official_deliverable`: one deliverable in the state a test needs, for the modules that only count them."""

from datetime import datetime
from io import StringIO
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group
from django.core.management import call_command

from apps.members.models import Membership, Role
from apps.members.services import RANKING_GROUPS
from apps.projects.work_fixtures import build_team, person

from ..models import (
    Assignment, AssignmentRole, Deliverable, DeliverableStatus, ProjectDepartment, Review, ReviewDecision, Season,
    Submission, WorkOrder, WorkOrderStatus,
)

ALGIERS = ZoneInfo("Africa/Algiers")


def build():
    t = build_team()
    call_command("seed_task_management", stdout=StringIO())
    t.season = Season.objects.get(is_active=True)
    t.season.scoring_cutoff_at = datetime(2026, 12, 31, 23, 0, tzinfo=ALGIERS)
    t.season.save()
    t.aero_lead = person("aerolead")
    Membership.objects.create(member=t.aero_lead, org_unit=t.aero, role=Role.objects.get(code="t-lead"))
    t.engineer2 = person("engineer2")
    Membership.objects.create(member=t.engineer2, org_unit=t.electronics, role=Role.objects.get(code="t-engineer"),
                              member_level="main")
    t.club_admin = person("clubadmin")
    t.club_admin.groups.add(Group.objects.get_or_create(name="Admins")[0])
    t.scorer = person("scorer")
    # Policy D-3: Confidential FCSS scoring belongs strictly to the 3 isolated Ranking roles/groups + superuser.
    for group_name in RANKING_GROUPS:
        t.scorer.groups.add(Group.objects.get_or_create(name=group_name)[0])
    return t


def official_deliverable(project, department, title, *, priority="", people=(), validated_at=None, work_order=None,
                         **fields):
    """In its own running Work Order unless `work_order` is given; the first of `people` leads it. `validated_at`: it was
    submitted, and its review validated it then."""
    if work_order is None:
        season, _ = Season.objects.get_or_create(is_active=True, defaults={"year": 2027, "label": "Season 2027"})
        ProjectDepartment.objects.get_or_create(project=project, org_unit=department)
        work_order = WorkOrder.objects.create(
            season=season, project=project, department=department, title=f"{title} (work order)", priority=priority,
            status=WorkOrderStatus.IN_PROGRESS,
        )
    if validated_at is not None:
        fields = {"status": DeliverableStatus.VALIDATED, "progress": 100, **fields}
    item = Deliverable.objects.create(
        work_order=work_order, title=title, **{"status": DeliverableStatus.IN_PROGRESS, "weight": 100, **fields}
    )
    for index, member in enumerate(people):
        role = AssignmentRole.MEMBER if index else AssignmentRole.LEAD
        Assignment.objects.create(deliverable=item, member=member, role=role)
    if validated_at is not None:
        submission = Submission.objects.create(deliverable=item, submission_number=1, is_complete=True)
        review = Review.objects.create(submission=submission, decision=ReviewDecision.VALIDATED)
        Review.objects.filter(pk=review.pk).update(reviewed_at=validated_at)
    return item
