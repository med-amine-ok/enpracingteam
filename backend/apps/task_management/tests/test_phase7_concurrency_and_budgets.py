"""Phase 7 comprehensive verification suite for `apps.task_management`:

1. Multithreaded `TransactionTestCase` concurrency tests:
   - Concurrent duplicate complete submissions -> 1 Submission, 1 FirstCompleteSubmissionSnapshot, idempotent (created True/False).
   - Concurrent opposing dependency cycle creation (`A -> B` vs `B -> A`) -> serialized by `pg_advisory_xact_lock`,
     exactly 1 succeeds and 1 fails with a cycle error, zero cycles persisted.
2. SQL query-count budget tests (`CaptureQueriesContext`):
   - Scaling-invariant query budgets on `/api/work/work-orders/`, `/api/work/deliverables/<id>/`,
     `/api/work/dashboard/`, `/api/work/proposals/`, and `/api/scoring/quality-inputs/`.
3. Static serializer leak audit & live confidentiality audit:
   - Every operational `*Member*` serializer class structurally omits all ranking/budget fields.
   - Live Member API responses and `/api/work/activity/` never expose ranking or budget fields/values.
4. Policy D-3 3-tier Ranking RBAC isolation:
   - Superuser + 3 isolated Ranking roles/groups (`ranking-admin`, `ranking-config-admin`, `ranking-publish-admin`).
   - Bare `is_staff` and `Admins` group receive 404 everywhere in `/api/scoring/*`.
   - Active Department Heads receive 200 on own-department `QualityInput` and 404 on other departments & all admin routes.
5. Policies D-1, D-2, D-4, Subsystems/LifecycleStep hooks, `TECHNICAL_PROGRAM` rollup, all 11 new endpoints,
   and PostgreSQL `CheckConstraint` / `UniqueConstraint` enforcement.
"""

from __future__ import annotations

import threading
from datetime import date, datetime
from decimal import Decimal

from django.contrib.auth.models import Group
from django.db import IntegrityError, connection, connections, transaction
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient, APITestCase

from apps.members.models import Membership, Role
from apps.projects.models import Project, ProjectHierarchyRole, ProjectStatus, ProjectType
from apps.projects.work_fixtures import person
from apps.subsystems.models import LifecycleStep, MemberSubsystem, Subsystem, SubsystemStatus, SubsystemStepProgress

from .. import serializers as s
from ..models import (
    ActivityLog,
    Assignment,
    Blocker,
    BlockerResolution,
    BlockerSeverity,
    BlockerStatus,
    Deliverable,
    DepProposalAction,
    DependencyLink,
    DependencyMilestoneRelease,
    DependencyProposal,
    FirstCompleteSubmissionSnapshot,
    LinkStatus,
    LinkType,
    QualityInput,
    ReleaseCondition,
    ScoreSnapshot,
    Submission,
    TimeInput,
    WorkOrder,
)
from ..services import dependencies, progress, submissions
from .fixtures import ALGIERS, build
from .test_workflows import DEADLINE, EVIDENCE, START, Api


# ---------------------------------------------------------------------------
# 1. Multithreaded Concurrency Tests (real PostgreSQL transactions + locks)
# ---------------------------------------------------------------------------


class ConcurrencyTests(TransactionTestCase):
    """Real multi-threaded PostgreSQL concurrency tests using `threading.Barrier`."""

    def _fixture_teardown(self):
        # PostgreSQL `"ranking".*` tables reference `public.task_management_*`, so Django's default
        # non-cascading `flush` fails unless we truncate with CASCADE (preserving contenttypes/permissions).
        from django.core.management.color import no_style

        preserve = {"django_content_type", "auth_permission", "django_migrations"}
        for db_name in self._databases_names(include_mirrors=False):
            conn = connections[db_name]
            tables = [
                t for t in conn.introspection.django_table_names(only_existing=True, include_views=False)
                if t not in preserve
            ]
            sql_list = conn.ops.sql_flush(
                no_style(), tables, reset_sequences=self.reset_sequences, allow_cascade=True
            )
            with conn.cursor() as cur:
                for sql in sql_list:
                    cur.execute(sql)

    def test_a_quality_mark_is_saved_outside_any_test_transaction(self):
        """As in real use: the other tests run inside a transaction, which hides a row lock taken without one."""
        Deliverable.objects.filter(pk=self.del_a.pk).update(status="validated")
        client = APIClient()
        client.force_authenticate(self.t.scorer)
        for mark in ("3", "4.5"):
            response = client.put(f"/api/scoring/quality-inputs/{self.del_a.pk}/",
                                  {"raw_quality": mark, "data_status": "complete", "note": "", "reason": ""}, format="json")
            self.assertEqual(response.status_code, 200, response.content[:300])
        self.assertEqual(QualityInput.objects.get(deliverable=self.del_a).raw_quality, Decimal("4.5"))

    def setUp(self):
        self.t = build()
        self.wo = WorkOrder.objects.create(
            season=self.t.season,
            department=self.t.electronics,
            title="Concurrent WO",
            code="WO-CONC-1",
            status="active",
            budget_tier=4,
            created_by=self.t.lead,
        )
        self.del_a = Deliverable.objects.create(
            work_order=self.wo,
            code="D-CONC-A",
            title="Deliverable A",
            acceptance_criteria="Verified",
            start_date=START,
            original_deadline=DEADLINE,
            weight=Decimal("50.000"),
            status="in_progress",
            created_by=self.t.lead,
        )
        self.del_b = Deliverable.objects.create(
            work_order=self.wo,
            code="D-CONC-B",
            title="Deliverable B",
            acceptance_criteria="Verified",
            start_date=START,
            original_deadline=DEADLINE,
            weight=Decimal("50.000"),
            status="ready",
            created_by=self.t.lead,
        )
        Assignment.objects.create(deliverable=self.del_a, member=self.t.engineer, is_active=True, assigned_by=self.t.lead)
        Assignment.objects.create(deliverable=self.del_b, member=self.t.engineer, is_active=True, assigned_by=self.t.lead)

    def test_concurrent_duplicate_submissions_are_idempotent_with_single_fcss(self):
        barrier = threading.Barrier(2)
        results: list[tuple[int, bool]] = []
        errors: list[Exception] = []
        lock = threading.Lock()

        def worker():
            try:
                barrier.wait(timeout=10)
                sub, created = submissions.submit(
                    self.t.engineer,
                    Deliverable.objects.get(pk=self.del_a.pk),
                    "Concurrent final submit",
                    EVIDENCE,
                    True,
                )
                with lock:
                    results.append((sub.pk, created))
            except Exception as exc:  # pragma: no cover - surfaced in assertion
                with lock:
                    errors.append(exc)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=worker), threading.Thread(target=worker)]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=15)

        self.assertEqual(errors, [], f"Unexpected concurrency error(s): {errors}")
        self.assertEqual(len(results), 2)
        sub_ids = {row[0] for row in results}
        created_flags = sorted(row[1] for row in results)
        self.assertEqual(len(sub_ids), 1, "Both threads must converge on the exact same Submission")
        self.assertEqual(created_flags, [False, True], "One thread creates, the duplicate thread returns idempotently")
        self.assertEqual(Submission.objects.filter(deliverable=self.del_a).count(), 1)
        self.assertEqual(FirstCompleteSubmissionSnapshot.objects.filter(deliverable=self.del_a).count(), 1)

    def test_concurrent_opposing_dependency_cycle_creation_is_serialized_with_zero_cycles(self):
        barrier = threading.Barrier(2)
        outcomes: list[str] = []
        lock = threading.Lock()

        def worker(prereq_id: int, dep_id: int, label: str):
            try:
                barrier.wait(timeout=10)
                dependencies.create(
                    self.t.lead,
                    Deliverable.objects.get(pk=prereq_id),
                    Deliverable.objects.get(pk=dep_id),
                    LinkType.BLOCKS,
                    ReleaseCondition.VALIDATED,
                    None,
                    f"link {label}",
                )
                with lock:
                    outcomes.append(f"ok:{label}")
            except ValidationError as exc:
                with lock:
                    outcomes.append(f"rejected:{label}:{exc.detail}")
            except Exception as exc:  # pragma: no cover
                with lock:
                    outcomes.append(f"err:{label}:{type(exc).__name__}:{exc}")
            finally:
                connections.close_all()

        t1 = threading.Thread(target=worker, args=(self.del_a.pk, self.del_b.pk, "A->B"))
        t2 = threading.Thread(target=worker, args=(self.del_b.pk, self.del_a.pk, "B->A"))
        t1.start()
        t2.start()
        t1.join(timeout=15)
        t2.join(timeout=15)

        ok_outcomes = [o for o in outcomes if o.startswith("ok:")]
        rejected_outcomes = [o for o in outcomes if o.startswith("rejected:") and "cycle" in o.lower()]
        self.assertEqual(len(ok_outcomes), 1, f"Exactly one direction must succeed; outcomes={outcomes}")
        self.assertEqual(len(rejected_outcomes), 1, f"Opposing direction must be rejected as cycle; outcomes={outcomes}")
        self.assertEqual(DependencyLink.objects.filter(link_status=LinkStatus.ACTIVE).count(), 1)


# ---------------------------------------------------------------------------
# 2. SQL Query-Count Budgets
# ---------------------------------------------------------------------------


class QueryBudgetTests(Api, APITestCase):
    """Ensure hot operational & scoring endpoints stay within tight, scaling-invariant SQL query budgets."""

    @classmethod
    def setUpTestData(cls):
        cls.t = build()

    def _seed_work_orders(self, count: int) -> list[tuple[dict, list[dict]]]:
        created = []
        for _idx in range(count):
            wo, items = self.active_plan(
                weights=(Decimal("50"), Decimal("50")),
                members=[self.t.engineer, self.t.engineer2],
                budget=4,
            )
            created.append((wo, items))
        return created

    def test_work_orders_list_query_count_does_not_scale_with_rows(self):
        self._seed_work_orders(2)
        self.client.force_authenticate(self.t.engineer)
        with CaptureQueriesContext(connection) as small_ctx:
            resp_small = self.client.get("/api/work/work-orders/")
        self.assertEqual(resp_small.status_code, 200)
        self.assertEqual(resp_small.json()["count"], 2)

        self._seed_work_orders(6)
        self.client.force_authenticate(self.t.engineer)
        with CaptureQueriesContext(connection) as large_ctx:
            resp_large = self.client.get("/api/work/work-orders/")
        self.assertEqual(resp_large.status_code, 200)
        self.assertEqual(resp_large.json()["count"], 8)

        self.assertEqual(
            len(small_ctx),
            len(large_ctx),
            f"N+1 detected on /api/work/work-orders/: 2 rows={len(small_ctx)} queries, 8 rows={len(large_ctx)} queries",
        )
        self.assertLessEqual(len(large_ctx), 10, f"Too many queries on /api/work/work-orders/: {len(large_ctx)}")

    def test_deliverable_detail_dashboard_proposals_and_quality_inputs_stay_bounded(self):
        created = self._seed_work_orders(3)
        target_del_id = created[0][1][0]["id"]
        # Create a proposal for inbox + validate deliverables for quality-inputs list.
        self.work_order(self.t.engineer, title="Member Proposal A")
        self.work_order(self.t.engineer, title="Member Proposal B")
        for _, items in created:
            for item in items:
                self.call(self.t.engineer, "post", f"deliverables/{item['id']}/start/", None, 200)
                sub = self.call(self.t.engineer, "post", f"deliverables/{item['id']}/submit/", {"evidence": EVIDENCE}, 201)
                sub_id = sub.json()["submissions"][0]["id"]
                self.call(self.t.lead, "post", f"submissions/{sub_id}/review/", {"decision": "validated"}, 201)

        self.client.force_authenticate(self.t.engineer)
        with CaptureQueriesContext(connection) as detail_ctx:
            r_detail = self.client.get(f"/api/work/deliverables/{target_del_id}/")
        self.assertEqual(r_detail.status_code, 200)
        self.assertLessEqual(len(detail_ctx), 22, f"Deliverable detail used {len(detail_ctx)} queries")

        with CaptureQueriesContext(connection) as dash_ctx:
            r_dash = self.client.get("/api/work/dashboard/")
        self.assertEqual(r_dash.status_code, 200)
        self.assertLessEqual(len(dash_ctx), 24, f"Dashboard used {len(dash_ctx)} queries")

        self.client.force_authenticate(self.t.lead)
        with CaptureQueriesContext(connection) as prop_ctx:
            r_prop = self.client.get("/api/work/proposals/")
        self.assertEqual(r_prop.status_code, 200)
        self.assertLessEqual(len(prop_ctx), 22, f"Proposals inbox used {len(prop_ctx)} queries")

        self.client.force_authenticate(self.t.scorer)
        with CaptureQueriesContext(connection) as qi_ctx:
            r_qi = self.client.get("/api/scoring/quality-inputs/")
        self.assertEqual(r_qi.status_code, 200)
        self.assertEqual(len(r_qi.json()), 6)
        self.assertLessEqual(len(qi_ctx), 14, f"Quality inputs list used {len(qi_ctx)} queries (possible N+1)")


# ---------------------------------------------------------------------------
# 3. Static Serializer Confidentiality Audit + Live Activity Scrubbing
# ---------------------------------------------------------------------------


class StaticAndLiveConfidentialityAuditTests(Api, APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build()

    FORBIDDEN_MEMBER_FIELDS = {
        "budget_tier",
        "weight",
        "allocated_points",
        "credit_plan",
        "plan_problems",
        "rubric",
        "scoring_cutoff_at",
        "raw_quality",
        "quality_factor",
        "time_factor",
        "revision_penalty",
        "earned_points",
        "score",
        "ranking",
        "formula_version",
        "is_attributable",
        "attribution_reason",
    }

    MEMBER_SERIALIZER_CLASSES = (
        s.SeasonMemberSerializer,
        s.WorkOrderMemberSerializer,
        s.WorkOrderMemberDetailSerializer,
        s.DeliverableMemberSerializer,
        s.DeliverableMemberDetailSerializer,
        s.SubmissionMemberSerializer,
        s.ReviewMemberSerializer,
        s.MilestoneSerializer,
        s.AssignmentSerializer,
        s.DependencyLinkSerializer,
        s.WorkBlockerSerializer,
    )

    def test_every_member_serializer_structurally_omits_ranking_and_budget_fields(self):
        for cls in self.MEMBER_SERIALIZER_CLASSES:
            declared = set(cls().get_fields().keys())
            leaked = declared & self.FORBIDDEN_MEMBER_FIELDS
            self.assertEqual(leaked, set(), f"{cls.__name__} structurally declares forbidden field(s): {leaked}")

    def test_live_activity_endpoint_hides_budget_actions_and_scrubs_ranking_keys_for_members(self):
        wo, (item,) = self.active_plan(budget=4)
        # Inject an operational activity entry carrying a sensitive key in old/new payload to verify scrubbing.
        ActivityLog.objects.create(
            entity_type="deliverable",
            entity_id=item["id"],
            action="status_changed",
            actor=self.t.lead,
            work_order_id=wo["id"],
            deliverable_id=item["id"],
            old_value={"status": "ready", "weight": "100.000", "raw_quality": "4.5"},
            new_value={"status": "in_progress", "budget_tier": 4, "earned_points": "1.8000"},
            reason="audit scrub test",
        )
        # Members see neither budget_changed/weight_changed rows nor sensitive keys inside old_value/new_value.
        member_rows = self.call(self.t.engineer, "get", "activity/", expect=200).json()["results"]
        actions = {row["action"] for row in member_rows}
        self.assertNotIn("budget_changed", actions)
        self.assertNotIn("weight_changed", actions)
        scrub_row = next(r for r in member_rows if r["reason"] == "audit scrub test")
        self.assertEqual(scrub_row["old_value"], {"status": "ready"})
        self.assertEqual(scrub_row["new_value"], {"status": "in_progress"})

        # Heads of the WO's department DO see budget/weight audit rows.
        head_rows = self.call(self.t.lead, "get", f"activity/?work_order={wo['id']}", expect=200).json()["results"]
        head_actions = {row["action"] for row in head_rows}
        self.assertIn("budget_changed", head_actions)
        self.assertIn("weight_changed", head_actions)

        # Member season list omits scoring_cutoff_at; scorer sees it.
        m_seasons = self.call(self.t.engineer, "get", "seasons/", expect=200).json()
        self.assertNotIn("scoring_cutoff_at", m_seasons[0])
        s_seasons = self.call(self.t.scorer, "get", "seasons/", expect=200).json()
        self.assertIn("scoring_cutoff_at", s_seasons[0])


# ---------------------------------------------------------------------------
# 4. Policy D-3: 3-Tier Ranking RBAC Isolation Tests
# ---------------------------------------------------------------------------


class RankingThreeTierRbacTests(Api, APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build()
        cls.rk_admin = person("rkadmin")
        cls.rk_admin.groups.add(Group.objects.get_or_create(name="Ranking Admins")[0])

        cls.rk_config = person("rkconfig")
        cls.rk_config.groups.add(Group.objects.get_or_create(name="Ranking Config Admins")[0])

        cls.rk_publish = person("rkpublish")
        cls.rk_publish.groups.add(Group.objects.get_or_create(name="Ranking Publish Admins")[0])

        cls.bare_staff = person("barestaff")
        cls.bare_staff.is_staff = True
        cls.bare_staff.save(update_fields=["is_staff"])

        cls.role_based_rk_admin = person("rolerkadmin")
        rk_role, _ = Role.objects.get_or_create(
            code="ranking-admin",
            defaults={"name": "Ranking Admin", "is_leadership": False},
        )
        Membership.objects.create(member=cls.role_based_rk_admin, org_unit=cls.t.electronics, role=rk_role)

    def scoring(self, member, url, method="get", data=None):
        self.client.force_authenticate(member)
        return getattr(self.client, method)(f"/api/scoring/{url}", data, format="json")

    def setUp(self):
        self.wo_elec, (self.del_elec,) = self.active_plan()
        self.call(self.t.engineer, "post", f"deliverables/{self.del_elec['id']}/start/", None, 200)
        sub = self.call(self.t.engineer, "post", f"deliverables/{self.del_elec['id']}/submit/", {"evidence": EVIDENCE}, 201)
        self.call(self.t.lead, "post", f"submissions/{sub.json()['submissions'][0]['id']}/review/",
                  {"decision": "validated"}, 201)

        # Second validated deliverable in Aerodynamics for cross-dept Head scoping check.
        wo_aero = self.work_order(self.t.aero_lead, department=self.t.aero.pk, title="Aero Wing")
        self.call(self.t.aero_lead, "patch", f"work-orders/{wo_aero['id']}/", {"budget_tier": 3}, 200)
        self.del_aero = self.deliverable(wo_aero, self.t.aero_lead, title="Wing CFD", member_ids=[self.t.teammate.pk])
        self.call(self.t.aero_lead, "post", f"work-orders/{wo_aero['id']}/weights/",
                  {"weights": {str(self.del_aero["id"]): "100"}}, 200)
        self.call(self.t.aero_lead, "post", f"work-orders/{wo_aero['id']}/activate/", None, 200)
        self.call(self.t.aero_lead, "post", f"deliverables/{self.del_aero['id']}/mark-ready/", None, 200)
        self.call(self.t.teammate, "post", f"deliverables/{self.del_aero['id']}/start/", None, 200)
        sub_a = self.call(self.t.teammate, "post", f"deliverables/{self.del_aero['id']}/submit/", {"evidence": EVIDENCE}, 201)
        self.call(self.t.aero_lead, "post", f"submissions/{sub_a.json()['submissions'][0]['id']}/review/",
                  {"decision": "validated"}, 201)

    def test_bare_is_staff_and_club_admin_never_gain_scoring_access(self):
        routes = [
            "quality-inputs/", "formula-versions/", "runs/", "scores/", "dashboard/", "audit/",
            "inputs/time/", "scoring-config/", f"dashboards/department/{self.t.electronics.pk}/",
        ]
        for actor in (self.bare_staff, self.t.club_admin):
            self.assertNotIn("scoring", self.call(actor, "get", "me/", expect=200).json())
            for route in routes:
                self.assertEqual(self.scoring(actor, route).status_code, 404, f"{actor.email}:{route}")

    def test_three_tier_role_matrix_separation(self):
        # 1. Ranking Config Admin: formula-versions & scoring-config ONLY.
        self.assertEqual(self.scoring(self.rk_config, "formula-versions/").status_code, 200)
        self.assertEqual(self.scoring(self.rk_config, "scoring-config/").status_code, 200)
        self.assertEqual(
            self.scoring(
                self.rk_config, "formula-versions/", "post",
                {"code": "v2.0", "reason": "config tier test", "weight_effort": "0.35", "weight_complexity": "0.30",
                 "weight_uncertainty": "0.20", "weight_responsibility": "0.15"},
            ).status_code,
            201,
        )
        for denied in ("runs/", "scores/", "dashboard/", "audit/", "inputs/time/", "quality-inputs/"):
            self.assertEqual(self.scoring(self.rk_config, denied).status_code, 404, f"rk_config:{denied}")
        self.assertEqual(self.scoring(self.rk_config, "runs/", "post", {"season": self.t.season.pk}).status_code, 404)

        # 2. Ranking Publish Admin: runs & publish ONLY.
        self.assertEqual(self.scoring(self.rk_publish, "runs/").status_code, 200)
        run_resp = self.scoring(self.rk_publish, "runs/", "post", {"season": self.t.season.pk})
        self.assertEqual(run_resp.status_code, 201)
        run_id = run_resp.json()["id"]
        self.assertEqual(self.scoring(self.rk_publish, f"runs/{run_id}/publish/", "post", {"reason": "ok"}).status_code, 200)
        for denied in ("formula-versions/", "scoring-config/", "scores/", "dashboard/", "audit/", "inputs/time/"):
            self.assertEqual(self.scoring(self.rk_publish, denied).status_code, 404, f"rk_publish:{denied}")

        # 3. Ranking Admin (group OR role-based): read-only dashboards/scores/inputs/audit + quality-inputs, NO config/run mutations.
        for actor in (self.rk_admin, self.role_based_rk_admin):
            for allowed in (
                "dashboard/", "scores/", "audit/", "inputs/time/", "scoring-config/",
                "quality-inputs/", "formula-versions/", "runs/",
                f"dashboards/department/{self.t.electronics.pk}/",
            ):
                self.assertEqual(self.scoring(actor, allowed).status_code, 200, f"{actor.email}:{allowed}")
            self.assertEqual(
                self.scoring(actor, "runs/", "post", {"season": self.t.season.pk}).status_code, 404
            )
            self.assertEqual(
                self.scoring(
                    actor, "formula-versions/", "post",
                    {"code": "v9.9", "reason": "nope", "weight_effort": "0.35", "weight_complexity": "0.30",
                     "weight_uncertainty": "0.20", "weight_responsibility": "0.15"},
                ).status_code,
                404,
            )

        # 4. Option B: Department Heads receive 404 on ALL /api/scoring/quality-inputs/ routes!
        self.assertEqual(self.scoring(self.t.lead, "quality-inputs/").status_code, 404)
        self.assertEqual(
            self.scoring(self.t.lead, f"quality-inputs/{self.del_aero['id']}/", "put",
                         {"raw_quality": "4.0", "data_status": "complete"}).status_code,
            404,
        )
        self.assertEqual(
            self.scoring(self.t.lead, f"quality-inputs/{self.del_elec['id']}/", "put",
                         {"raw_quality": "4.0", "data_status": "complete"}).status_code,
            404,
        )
        # Ranking Admin sees all quality-inputs and can record quality.
        self.assertEqual(
            self.scoring(self.rk_admin, f"quality-inputs/{self.del_elec['id']}/", "put",
                         {"raw_quality": "4.0", "data_status": "complete"}).status_code,
            200,
        )


# ---------------------------------------------------------------------------
# 5. Policies D-1, D-2, D-4, Subsystems, TECHNICAL_PROGRAM, 11 New Endpoints & DB Constraints
# ---------------------------------------------------------------------------


class Phase7FeaturesAndConstraintsTests(Api, APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.t = build()

    def scoring(self, member, url, method="get", data=None, expect=200):
        self.client.force_authenticate(member)
        resp = getattr(self.client, method)(f"/api/scoring/{url}", data, format="json")
        self.assertEqual(resp.status_code, expect, resp.content[:600])
        return resp.json()

    def test_d1_d2_end_to_end_scoring_time_inputs_config_and_department_dashboard(self):
        """Non-attributable revision does NOT escalate index; unrounded intermediate Decimal precision;
        TimeInput.snapshot populated and exposed on /inputs/time/, /scoring-config/, and /dashboards/department/<id>/."""
        members = [self.t.engineer, self.t.engineer2, self.t.teammate]
        wo, (item, _rest) = self.active_plan(weights=(Decimal("33.333"), Decimal("66.667")), members=members, budget=5)
        self.call(self.t.engineer, "post", f"deliverables/{item['id']}/start/", None, 200)

        # Submission 1 (complete, on 18 June -> early T = 1.100) -> non-attributable CRITICAL revision
        s1 = self.call(self.t.engineer, "post", f"deliverables/{item['id']}/submit/", {"evidence": EVIDENCE}, 201).json()
        sub1_id = s1["submissions"][0]["id"]
        on_18_june = datetime(2026, 6, 18, 12, 0, tzinfo=ALGIERS)
        Submission.objects.filter(pk=sub1_id).update(submitted_at=on_18_june)
        FirstCompleteSubmissionSnapshot.objects.filter(submission_id=sub1_id).update(first_submitted_at=on_18_june)
        self.call(
            self.t.lead, "post", f"submissions/{sub1_id}/review/",
            {"decision": "revision_requested", "severity": "critical", "issues_summary": "Spec changed",
             "is_attributable": False, "attribution_reason": "External sponsor change"},
            201,
        )

        # Submission 2 -> attributable MINOR revision (must be attributable index 1 -> 0.0200, NOT 0.0250!)
        s2 = self.call(self.t.engineer, "post", f"deliverables/{item['id']}/submit/", {"evidence": EVIDENCE}, 201).json()
        sub2_id = s2["submissions"][1]["id"]
        self.call(
            self.t.lead, "post", f"submissions/{sub2_id}/review/",
            {"decision": "revision_requested", "severity": "minor", "issues_summary": "Typo in BOM",
             "is_attributable": True},
            201,
        )

        # Submission 3 -> Department Head validates operationally (cannot submit raw_quality under Option B);
        # Ranking Admin / Superuser records quality 4.5.
        s3 = self.call(self.t.engineer, "post", f"deliverables/{item['id']}/submit/", {"evidence": EVIDENCE}, 201).json()
        sub3_id = s3["submissions"][2]["id"]
        self.call(self.t.lead, "post", f"submissions/{sub3_id}/review/", {"decision": "validated", "raw_quality": "4.5"}, 403)
        self.call(self.t.lead, "post", f"submissions/{sub3_id}/review/", {"decision": "validated"}, 201)
        self.scoring(self.t.scorer, f"quality-inputs/{item['id']}/", "put", {"raw_quality": "4.5", "data_status": "complete"})

        run = self.scoring(self.t.scorer, "runs/", "post", {"season": self.t.season.pk}, expect=201)
        snap = ScoreSnapshot.objects.filter(calculation_run_id=run["id"], deliverable_id=item["id"]).first()
        self.assertIsNotNone(snap)
        self.assertEqual(snap.revision_penalty, Decimal("0.0200"))  # Policy D-1 verified!

        # Policy D-2 exact unrounded intermediate calculation:
        # alloc = 5 * 33.333 / 100 = 1.66665
        # q = (4.5 / 5) * (1 - 0.02) = 0.9 * 0.98 = 0.882
        # T = 1.1
        # earned_total = 1.66665 * 0.882 * 1.1 = 1.61698383
        # earned_each = 1.61698383 / 3 = 0.53899461 -> quantized 0.5390
        expected_each = (Decimal("5") * Decimal("33.333") / Decimal("100") * Decimal("0.9") * Decimal("0.98")
                         * Decimal("1.1") / Decimal("3")).quantize(Decimal("0.0001"))
        self.assertEqual(snap.earned_points, expected_each)

        # TimeInput.snapshot populated & endpoints respond cleanly (active_plan has 2 deliverables in season).
        ti = TimeInput.objects.get(deliverable_id=item["id"])
        self.assertEqual(ti.snapshot_id, FirstCompleteSubmissionSnapshot.objects.get(deliverable_id=item["id"]).pk)
        ti_list = self.scoring(self.t.scorer, f"inputs/time/?season={self.t.season.pk}")
        self.assertEqual(len(ti_list), 2)
        ti_filtered = self.scoring(self.t.scorer, f"inputs/time/?deliverable={item['id']}")
        self.assertEqual(len(ti_filtered), 1)
        self.assertEqual(ti_filtered[0]["snapshot"], ti.snapshot_id)
        ti_detail = self.scoring(self.t.scorer, f"inputs/time/{item['id']}/")
        self.assertEqual(ti_detail["time_factor"], "1.100")

        # Active scoring config endpoint
        cfg = self.scoring(self.t.scorer, "scoring-config/")
        self.assertEqual(cfg["code"], "v1.0")
        self.assertTrue(cfg["is_current"])

        # Department leaderboard dashboard endpoint
        dept_dash = self.scoring(
            self.t.scorer, f"dashboards/department/{self.t.electronics.pk}/?season={self.t.season.pk}"
        )
        self.assertEqual(dept_dash["department"]["id"], self.t.electronics.pk)
        self.assertEqual(dept_dash["deliverables_scored"], 1)
        self.assertEqual(dept_dash["member_count"], 3)
        self.assertEqual(len(dept_dash["members"]), 3)

    def test_d4_hard_locks_deliverable_dates_and_fcss_assignment_freeze(self):
        wo, (item,) = self.active_plan()
        del_url = f"deliverables/{item['id']}/"
        # Post-activation date lock: Head cannot mutate dates even with a reason.
        self.call(self.t.lead, "patch", del_url, {"original_deadline": "2026-06-25", "reason": "slip"}, 400)
        # Superuser requires a reason.
        self.call(self.t.admin, "patch", del_url, {"original_deadline": "2026-06-25"}, 400)
        self.call(self.t.admin, "patch", del_url, {"original_deadline": "2026-06-25", "reason": "approved extension"}, 200)

        # Before FCSS, assignment works and history is recorded.
        assigned_detail = self.call(self.t.lead, "post", del_url + "assign/", {"member": self.t.engineer2.pk}, 200).json()
        assign_e2 = next(a["id"] for a in assigned_detail["assignments"] if a["member"]["id"] == self.t.engineer2.pk)
        assign_e1 = next(a["id"] for a in assigned_detail["assignments"] if a["member"]["id"] == self.t.engineer.pk)
        self.call(self.t.lead, "post", f"assignments/{assign_e2}/unassign/", {"reason": "rebalanced"}, 204)
        hist = self.call(self.t.lead, "get", del_url + "assignments/history/", expect=200).json()
        self.assertGreaterEqual(len(hist), 2)

        # Start & submit complete -> FCSS created -> assign/unassign HARD FROZEN even for superuser!
        self.call(self.t.engineer, "post", del_url + "start/", None, 200)
        r1 = self.call(self.t.engineer, "post", del_url + "submit/", {"evidence": EVIDENCE}, 201)
        # Sequential idempotent duplicate submit returns 200 with exact same submission.
        r2 = self.call(self.t.engineer, "post", del_url + "submit/", {"evidence": EVIDENCE}, 200)
        self.assertEqual(r1.json()["submissions"][0]["id"], r2.json()["submissions"][0]["id"])
        self.assertIsNotNone(r2.json()["first_complete_submission_at"])
        head_detail = self.call(self.t.lead, "get", del_url, expect=200).json()
        self.assertFalse(head_detail["rights"]["assign"])

        self.call(self.t.lead, "post", del_url + "assign/", {"member": self.t.engineer2.pk}, 400)
        self.call(self.t.admin, "post", del_url + "assign/", {"member": self.t.engineer2.pk}, 400)
        self.call(self.t.admin, "post", f"assignments/{assign_e1}/unassign/", {"reason": "try"}, 400)

    def test_subsystems_lifecycle_mandatory_selection_and_auto_activation(self):
        project = Project.objects.create(
            name="FS-2026 Car",
            org_unit=self.t.electronics,
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            status=ProjectStatus.ACTIVE,
            season=self.t.season,
        )
        sub1 = Subsystem.objects.create(
            name="BMS", project=project, org_unit=self.t.electronics, status=SubsystemStatus.PLANNED
        )
        sub2 = Subsystem.objects.create(
            name="Wiring Harness", project=project, org_unit=self.t.electronics, status=SubsystemStatus.PLANNED
        )
        sub_aero = Subsystem.objects.create(
            name="Front Wing", project=project, org_unit=self.t.aero, status=SubsystemStatus.PLANNED
        )
        step = LifecycleStep.objects.create(step_order=91, name="Bench Testing", project=project)
        SubsystemStepProgress.objects.create(subsystem=sub1, lifecycle_step=step, step_order=91)

        # Assign engineer to 1 active incomplete subsystem -> auto-defaults on proposal!
        MemberSubsystem.objects.create(member=self.t.engineer, subsystem=sub1)
        prop_auto = self.work_order(self.t.engineer, title="Auto Sub WO", project=project.pk)
        self.assertEqual(prop_auto["subsystem"]["id"], sub1.pk)

        # Assign engineer to 2nd active incomplete subsystem -> omitting subsystem MUST fail with 400!
        MemberSubsystem.objects.create(member=self.t.engineer, subsystem=sub2)
        self.call(
            self.t.engineer, "post", "work-orders/",
            {"season": self.t.season.pk, "department": self.t.electronics.pk, "project": project.pk, "title": "Ambiguous"},
            400,
        )
        # Cross-department subsystem rejected with 400.
        self.call(
            self.t.lead, "post", "work-orders/",
            {"season": self.t.season.pk, "department": self.t.electronics.pk, "subsystem": sub_aero.pk, "title": "Wrong dept"},
            400,
        )
        # Explicit valid subsystem auto-derives project & activates PLANNED -> ACTIVE upon WO activation!
        wo = self.work_order(self.t.lead, title="BMS Work Order", subsystem=sub1.pk)
        self.assertEqual(wo["project"]["id"], project.pk)
        self.assertEqual(wo["subsystem"]["id"], sub1.pk)

        # Filter by ?subsystem=
        filtered = self.call(self.t.engineer, "get", f"work-orders/?subsystem={sub1.pk}", expect=200).json()["results"]
        self.assertEqual([w["id"] for w in filtered], [wo["id"]])

        self.call(self.t.lead, "patch", f"work-orders/{wo['id']}/", {"budget_tier": 3}, 200)
        item = self.deliverable(
            wo, self.t.lead, title="BMS Schematics", subsystem=sub1.pk, lifecycle_step=step.pk,
            member_ids=[self.t.engineer.pk],
        )
        self.assertEqual(item["lifecycle_step"]["id"], step.pk)
        self.call(self.t.lead, "post", f"work-orders/{wo['id']}/weights/", {"weights": {str(item["id"]): "100"}}, 200)
        self.call(self.t.lead, "post", f"work-orders/{wo['id']}/activate/", None, 200)
        sub1.refresh_from_db()
        self.assertEqual(sub1.status, SubsystemStatus.ACTIVE)

    def test_technical_program_progress_rollup_and_season_container_exclusion(self):
        program = Project.objects.create(
            name="Formula Student 2026 Program",
            org_unit=self.t.electronics,
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PROGRAM,
            status=ProjectStatus.ACTIVE,
            season=self.t.season,
        )
        child_a = Project.objects.create(
            name="FS-2026 Chassis",
            org_unit=self.t.electronics,
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PART,
            parent_project=program,
            status=ProjectStatus.ACTIVE,
            season=self.t.season,
        )
        child_b = Project.objects.create(
            name="FS-2026 Powertrain",
            org_unit=self.t.electronics,
            project_type=ProjectType.TECHNICAL,
            hierarchy_role=ProjectHierarchyRole.PART,
            parent_project=program,
            status=ProjectStatus.ACTIVE,
            season=self.t.season,
        )
        wo_a = self.work_order(self.t.lead, project=child_a.pk, title="Chassis WO")
        wo_b = self.work_order(self.t.lead, project=child_b.pk, title="Powertrain WO")
        d_a = self.deliverable(wo_a, self.t.lead, title="Frame", member_ids=[self.t.engineer.pk])
        d_b = self.deliverable(wo_b, self.t.lead, title="Inverter", member_ids=[self.t.engineer.pk])
        Deliverable.objects.filter(pk=d_a["id"]).update(progress=100, weight=Decimal("100"))
        Deliverable.objects.filter(pk=d_b["id"]).update(progress=50, weight=Decimal("100"))

        prog_val, _ = progress.project_progress(program)
        self.assertEqual(prog_val, Decimal("75.0"))

        overview = self.call(self.t.lead, "get", f"seasons/{self.t.season.pk}/overview/", expect=200).json()
        project_ids = [p["id"] for p in overview["projects"]]
        self.assertNotIn(program.pk, project_ids, "TECHNICAL_PROGRAM container must be excluded from season overview")
        self.assertIn(child_a.pk, project_ids)
        self.assertIn(child_b.pk, project_ids)

    def test_new_operational_endpoints_wo_complete_history_resume_dep_proposals_and_blocker_involvement(self):
        wo, (a, b, c) = self.active_plan(weights=(Decimal("40"), Decimal("30"), Decimal("30")))
        # 1. WO history records creation + activation transitions.
        wo_hist = self.call(self.t.lead, "get", f"work-orders/{wo['id']}/history/", expect=200).json()
        self.assertTrue(any(row["to_status"] == "active" for row in wo_hist))
        # Explicit complete fails before deliverables are validated.
        self.call(self.t.lead, "post", f"work-orders/{wo['id']}/complete/", {}, 400)

        # 2. Deliverable resume from revision_requested -> in_progress.
        self.call(self.t.engineer, "post", f"deliverables/{a['id']}/start/", None, 200)
        sub = self.call(self.t.engineer, "post", f"deliverables/{a['id']}/submit/", {"evidence": EVIDENCE}, 201).json()
        self.call(
            self.t.lead, "post", f"submissions/{sub['submissions'][0]['id']}/review/",
            {"decision": "revision_requested", "severity": "minor", "issues_summary": "Fix margin"},
            201,
        )
        resumed = self.call(self.t.engineer, "post", f"deliverables/{a['id']}/resume/", None, 200).json()
        self.assertEqual(resumed["status"], "in_progress")

        # 3. DependencyProposal CHANGE & REMOVE + DependencyMilestoneRelease + manual-release-audit.
        m = self.call(self.t.engineer, "post", f"deliverables/{a['id']}/milestones/", {"title": "Freeze CAD"}, 201).json()
        link = self.call(
            self.t.lead, "post", "dependencies/",
            {"prerequisite": a["id"], "dependent": b["id"], "release_condition": "milestone_completed",
             "release_milestone": m["id"]},
            201,
        ).json()
        # Complete milestone -> creates DependencyMilestoneRelease record.
        self.call(self.t.engineer, "post", f"milestones/{m['id']}/complete/", {"is_completed": True}, 200)
        self.assertTrue(DependencyMilestoneRelease.objects.filter(dependency_link_id=link["id"]).exists())

        # Create a separate link (a -> c) to test CHANGE proposal, manual-release-audit, and REMOVE proposal.
        link2 = self.call(
            self.t.lead, "post", "dependencies/",
            {"prerequisite": a["id"], "dependent": c["id"], "link_type": "relates_to", "release_condition": "validated"},
            201,
        ).json()
        # Propose CHANGE to link_type=blocks & release_condition=validated (a is in_progress -> link2 stays waiting).
        prop_change = self.call(
            self.t.engineer, "post", "dependency-proposals/",
            {"action": DepProposalAction.CHANGE, "dependency_link": link2["id"], "link_type": "blocks",
             "release_condition": "validated", "reason": "Actually blocks assembly until validated"},
            201,
        ).json()
        self.call(self.t.lead, "post", f"dependency-proposals/{prop_change['id']}/approve/", {}, 200)
        link2_refreshed = DependencyLink.objects.get(pk=link2["id"])
        self.assertEqual(link2_refreshed.release_condition, ReleaseCondition.VALIDATED)
        self.assertEqual(link2_refreshed.link_type, LinkType.BLOCKS)

        # Manual release + audit endpoint
        self.call(self.t.lead, "post", f"dependencies/{link2['id']}/manual-release/", {"reason": "Bypassed by head"}, 200)
        audit_rows = self.call(self.t.lead, "get", f"dependencies/{link2['id']}/manual-release-audit/", expect=200).json()
        self.assertEqual(len(audit_rows), 1)
        self.assertEqual(audit_rows[0]["reason"], "Bypassed by head")

        # Propose REMOVE on link2
        prop_rem = self.call(
            self.t.engineer, "post", "dependency-proposals/",
            {"action": DepProposalAction.REMOVE, "dependency_link": link2["id"], "reason": "No longer needed"},
            201,
        ).json()
        self.call(self.t.lead, "post", f"dependency-proposals/{prop_rem['id']}/approve/", {}, 200)
        self.assertEqual(DependencyLink.objects.get(pk=link2["id"]).link_status, LinkStatus.CANCELLED)

        # 4. Blocker involvement POST/DELETE + validate_impact relief fields + BlockerResolution on resolve.
        blk = self.call(
            self.t.engineer, "post", "blockers/",
            {"deliverable": b["id"], "severity": "high", "description": "CNC queue", "impact": "partial"},
            201,
        ).json()
        blk_inv = self.call(
            self.t.lead, "post", f"blockers/{blk['id']}/involvement/",
            {"member": self.t.engineer2.pk, "involvement_role": "resolver", "note": "machining support"},
            201,
        ).json()
        self.assertIn(self.t.engineer2.pk, [i["member"]["id"] for i in blk_inv["involvements"]])
        blk_after_del = self.call(
            self.t.lead, "delete", f"blockers/{blk['id']}/involvement/{self.t.engineer2.pk}/", None, 200
        ).json()
        self.assertNotIn(self.t.engineer2.pk, [i["member"]["id"] for i in blk_after_del["involvements"]])

        validated_blk = self.call(
            self.t.lead, "post", f"blockers/{blk['id']}/validate-impact/",
            {"impact_confirmed": True, "impact_note": "Verified 3-day machine delay",
             "relief_approved": True, "relief_days": 3},
            200,
        ).json()
        self.assertTrue(validated_blk["validation"]["relief_approved"])
        self.assertEqual(validated_blk["validation"]["relief_days"], 3)

        resolved_blk = self.call(
            self.t.lead, "post", f"blockers/{blk['id']}/resolve/", {"note": "Machined on backup mill"}, 200
        ).json()
        self.assertEqual(resolved_blk["resolution"]["resolution_note"], "Machined on backup mill")
        self.assertTrue(BlockerResolution.objects.filter(blocker_id=blk["id"]).exists())

        # 5. Validate all deliverables and test explicit WO complete endpoint (when manually reopened back to in_progress).
        for del_item in (a, b, c):
            if Deliverable.objects.get(pk=del_item["id"]).status == "ready":
                self.call(self.t.engineer, "post", f"deliverables/{del_item['id']}/start/", None, 200)
            s_resp = self.call(self.t.engineer, "post", f"deliverables/{del_item['id']}/submit/", {"evidence": EVIDENCE}, 201).json()
            latest_sub = s_resp["submissions"][-1]["id"]
            self.call(self.t.lead, "post", f"submissions/{latest_sub}/review/", {"decision": "validated"}, 201)
        WorkOrder.objects.filter(pk=wo["id"]).update(status="in_progress")
        completed_wo = self.call(self.t.lead, "post", f"work-orders/{wo['id']}/complete/", {"reason": "All done"}, 200).json()
        self.assertEqual(completed_wo["status"], "completed")

    def test_postgresql_check_and_unique_constraints_are_enforced_at_db_level(self):
        wo, (a, b) = self.active_plan(weights=(Decimal("50"), Decimal("50")))
        # 1. ck_wo_budget_tier (must be 1..5)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                WorkOrder.objects.create(
                    season=self.t.season, department=self.t.electronics, title="Bad tier", budget_tier=6
                )
        # 2. ck_del_dates (original_deadline >= start_date)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Deliverable.objects.create(
                    work_order_id=wo["id"], title="Bad dates", start_date=date(2026, 6, 20),
                    original_deadline=date(2026, 6, 10),
                )
        # 3. ck_dep_no_self
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DependencyLink.objects.create(prerequisite_id=a["id"], dependent_id=a["id"])
        # 4. ck_dlp_action (action must be one of add/remove/change)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DependencyProposal.objects.create(
                    action="invalid_action",
                    dependency_link=None,
                    proposed_prerequisite_id=a["id"],
                    proposed_dependent_id=b["id"],
                    proposed_by=self.t.engineer,
                    justification="invalid action",
                )
        # 5. ck_blocker_resolution (resolved requires non-empty resolution_note)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Blocker.objects.create(
                    deliverable_id=a["id"], severity=BlockerSeverity.HIGH, description="x",
                    status=BlockerStatus.RESOLVED, resolution_note="",
                )
