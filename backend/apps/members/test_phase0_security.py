"""Phase 0 security & bug regression tests (SEC-02, SEC-13, SEC-14, SEC-15, join_projects)."""

from datetime import date
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import Group
from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from apps.members import rate_limit
from apps.members.access import ADMINS_GROUP, DEPARTMENT_HEADS_GROUP
from apps.members.models import LoginOTP, Member, MemberRoleType, Membership, OrgUnit, OrgUnitType, Role, RoleScope
from apps.projects.models import Project, ProjectMember, ProjectStatus, ProjectType
from apps.task_management.tests.fixtures import official_deliverable


class Phase0MembersSecurityTests(APITestCase):
    def setUp(self):
        self.unit = OrgUnit.objects.create(code="dept-elec", name="Electronics", type=OrgUnitType.TECHNICAL_DEPARTMENT)
        self.role_member = Role.objects.create(
            code="fs-member", name="FS Member", role_type=MemberRoleType.MEMBER, scope=RoleScope.TECHNICAL
        )
        self.role_head = Role.objects.create(
            code="elec-lead",
            name="Electronics Lead",
            role_type=MemberRoleType.HEAD_OF_DEPARTMENT,
            scope=RoleScope.TECHNICAL,
            is_leadership=True,
        )
        self.superuser = Member.objects.create_superuser(
            email="su@g.enp.edu.dz", password="Password123!", first_name="Super", last_name="User"
        )
        self.club_admin = Member.objects.create_user(
            email="admin@g.enp.edu.dz", password=None, first_name="Club", last_name="Admin"
        )
        self.club_admin.groups.add(Group.objects.get_or_create(name=ADMINS_GROUP)[0])
        self.regular = Member.objects.create_user(
            email="regular@g.enp.edu.dz", password=None, first_name="Regular", last_name="Member"
        )
        Membership.objects.create(member=self.regular, org_unit=self.unit, role=self.role_member)
        self.project = Project.objects.create(
            name="EV 2027",
            key="EV27",
            project_type=ProjectType.TECHNICAL,
            org_unit=self.unit,
            status=ProjectStatus.ACTIVE,
        )

    def test_sec02_non_superuser_admin_cannot_manage_or_change_superuser_email(self):
        su_membership = Membership.objects.create(member=self.superuser, org_unit=self.unit, role=self.role_member)
        self.client.force_authenticate(self.club_admin)

        self.assertEqual(self.client.get(f"/api/members/{self.superuser.pk}/manage/").status_code, 403)
        patch_resp = self.client.patch(
            f"/api/members/{self.superuser.pk}/manage/",
            {"email": "attacker@g.enp.edu.dz"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, 403)
        self.superuser.refresh_from_db()
        self.assertEqual(self.superuser.email, "su@g.enp.edu.dz")

        add_m = self.client.post(
            f"/api/members/{self.superuser.pk}/manage/memberships/",
            {"org_unit_id": self.unit.pk, "role_id": self.role_head.pk},
            format="json",
        )
        self.assertEqual(add_m.status_code, 403)
        end_m = self.client.post(f"/api/members/{self.superuser.pk}/manage/memberships/{su_membership.pk}/end/")
        self.assertEqual(end_m.status_code, 403)

        # A superuser may still manage a superuser.
        self.client.force_authenticate(self.superuser)
        self.assertEqual(self.client.get(f"/api/members/{self.superuser.pk}/manage/").status_code, 200)

    def test_sec13_refresh_and_logout_require_matching_csrf_token_when_cookies_present(self):
        _otp, code = LoginOTP.issue(self.regular)
        login = self.client.post("/api/auth/otp/verify/", {"email": self.regular.email, "code": code})
        self.assertEqual(login.status_code, 200)
        refresh = login.cookies[settings.AUTH_COOKIE_REFRESH].value
        csrf = login.cookies[settings.AUTH_COOKIE_CSRF].value

        # Missing header -> 403 on refresh & logout
        self.client.cookies.clear()
        self.client.cookies[settings.AUTH_COOKIE_REFRESH] = refresh
        self.client.cookies[settings.AUTH_COOKIE_CSRF] = csrf
        self.assertEqual(self.client.post("/api/auth/refresh/").status_code, 403)
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 403)

        # Mismatched header -> 403 on refresh & logout
        self.assertEqual(self.client.post("/api/auth/refresh/", HTTP_X_CSRF_TOKEN="wrong").status_code, 403)
        self.assertEqual(self.client.post("/api/auth/logout/", HTTP_X_CSRF_TOKEN="wrong").status_code, 403)

        # Matching header -> 200 on refresh, then 200 on logout
        refreshed = self.client.post("/api/auth/refresh/", HTTP_X_CSRF_TOKEN=csrf)
        self.assertEqual(refreshed.status_code, 200)
        new_csrf = refreshed.cookies[settings.AUTH_COOKIE_CSRF].value
        self.client.cookies[settings.AUTH_COOKIE_CSRF] = new_csrf
        self.client.cookies[settings.AUTH_COOKIE_REFRESH] = refreshed.cookies[settings.AUTH_COOKIE_REFRESH].value
        self.assertEqual(self.client.post("/api/auth/logout/", HTTP_X_CSRF_TOKEN=new_csrf).status_code, 200)

    def test_sec14_soft_delete_revokes_staff_and_hides_closed_account_from_regular_members(self):
        head = Member.objects.create_user(
            email="head@g.enp.edu.dz", password=None, first_name="Dept", last_name="Head", is_staff=True
        )
        head.groups.add(Group.objects.get_or_create(name=DEPARTMENT_HEADS_GROUP)[0])
        Membership.objects.create(member=head, org_unit=self.unit, role=self.role_head)
        # Create a protected reference so DELETE triggers soft-close instead of hard delete.
        official_deliverable(self.project, self.unit, "Build BMS", people=[head])

        self.client.force_authenticate(self.club_admin)
        resp = self.client.delete(f"/api/members/{head.pk}/manage/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"deleted": False})

        head.refresh_from_db()
        self.assertFalse(head.is_active)
        self.assertFalse(head.is_staff)
        self.assertFalse(head.groups.filter(name=DEPARTMENT_HEADS_GROUP).exists())

        # Closed accounts return 404 to regular members, 200 to club admins.
        self.client.force_authenticate(self.regular)
        self.assertEqual(self.client.get(f"/api/members/{head.pk}/").status_code, 404)
        self.client.force_authenticate(self.club_admin)
        self.assertEqual(self.client.get(f"/api/members/{head.pk}/").status_code, 200)

    def test_join_projects_reactivates_ended_project_member_without_integrity_error(self):
        pm = ProjectMember.objects.create(
            project=self.project,
            member=self.regular,
            start_date=date(2026, 9, 1),
            end_date=date(2026, 10, 1),
            is_active=False,
        )
        self.client.force_authenticate(self.club_admin)
        resp = self.client.patch(
            f"/api/members/{self.regular.pk}/manage/",
            {"project_ids": [self.project.pk]},
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        pm.refresh_from_db()
        self.assertTrue(pm.is_active)
        self.assertIsNone(pm.end_date)


class RateLimitRaceTests(SimpleTestCase):
    def test_sec15_check_and_increment_retries_if_key_expires_before_incr(self):
        with (
            patch.object(rate_limit.cache, "add") as mock_add,
            patch.object(rate_limit.cache, "incr", side_effect=[ValueError("Key not found"), 1]) as mock_incr,
        ):
            self.assertTrue(rate_limit.check_and_increment("otp:test:race", limit=5, window_seconds=60))
        self.assertEqual(mock_add.call_count, 2)
        self.assertEqual(mock_incr.call_count, 2)
