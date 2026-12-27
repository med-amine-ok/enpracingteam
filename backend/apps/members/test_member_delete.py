"""Club admins delete members from the directory: for good when nothing in the ERP names them, else their account is
closed and they leave the team (their past work keeps their name)."""

from rest_framework.test import APITestCase

from apps.members.models import Member, Membership
from apps.projects.models import ProjectMember
from apps.projects.work_fixtures import build_team
from apps.task_management.models import WorkOrder
from apps.task_management.tests.fixtures import official_deliverable


class MemberDeleteTests(APITestCase):
    def setUp(self):
        self.t = build_team()
        self.client.force_authenticate(self.t.admin)

    def delete(self, member):
        return self.client.delete(f"/api/members/{member.pk}/manage/")

    def listed(self):
        rows = self.client.get("/api/members/").json()
        rows = rows["results"] if isinstance(rows, dict) else rows
        return {row["id"] for row in rows}

    def test_a_member_without_history_is_deleted_for_good(self):
        answer = self.delete(self.t.outsider)
        self.assertEqual((answer.status_code, answer.json()), (200, {"deleted": True}))
        self.assertFalse(Member.objects.filter(pk=self.t.outsider.pk).exists())

    def test_a_member_with_work_leaves_the_team_and_the_directory(self):
        work = official_deliverable(self.t.ev, self.t.electronics, "Wire", people=[self.t.teammate]).work_order
        WorkOrder.objects.filter(pk=work.pk).update(created_by=self.t.teammate)
        answer = self.delete(self.t.teammate)
        self.assertEqual((answer.status_code, answer.json()), (200, {"deleted": False}))
        self.t.teammate.refresh_from_db()
        self.assertFalse(self.t.teammate.is_active)
        self.assertFalse(Membership.objects.filter(member=self.t.teammate, end_date__isnull=True).exists())
        self.assertFalse(ProjectMember.objects.filter(member=self.t.teammate, end_date__isnull=True).exists())
        self.assertNotIn(self.t.teammate.pk, self.listed())
        self.assertTrue(WorkOrder.objects.filter(created_by=self.t.teammate).exists())

    def test_only_club_admins_delete_and_never_themselves(self):
        for member in (self.t.lead, self.t.engineer):
            self.client.force_authenticate(member)
            self.assertEqual(self.delete(self.t.outsider).status_code, 403)
        self.client.force_authenticate(self.t.admin)
        self.assertEqual(self.delete(self.t.admin).status_code, 403)
        self.assertTrue(Member.objects.filter(pk=self.t.outsider.pk).exists())


class InformationSystemsLeadTests(APITestCase):
    """The Information Systems Lead runs the ERP: a club admin, who may delete members."""

    def test_the_information_systems_lead_is_a_club_admin(self):
        from apps.members.access import INFORMATION_SYSTEMS_LEAD_ROLE, is_club_admin
        from apps.members.models import MemberRoleType, OrgUnit, OrgUnitType, Role, RoleScope

        t = build_team()
        unit = OrgUnit.objects.create(code="t-is", name="Information Systems", type=OrgUnitType.CLUB_DEPARTMENT)
        role = Role.objects.create(code=INFORMATION_SYSTEMS_LEAD_ROLE, name="Information Systems Lead",
                                   role_type=MemberRoleType.HEAD_OF_DEPARTMENT, scope=RoleScope.CLUB,
                                   is_leadership=True)
        Membership.objects.create(member=t.lead, org_unit=unit, role=role, is_primary=False)
        self.assertTrue(is_club_admin(t.lead))
        self.assertTrue(t.lead.groups.filter(name="Admins").exists())
        self.client.force_authenticate(t.lead)
        self.assertTrue(self.client.get("/api/members/add/").json()["can_manage"])
        self.assertEqual(self.client.delete(f"/api/members/{t.outsider.pk}/manage/").json(), {"deleted": True})
