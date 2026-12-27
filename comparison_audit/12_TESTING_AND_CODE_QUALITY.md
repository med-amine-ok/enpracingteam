# 12 — Testing and Code Quality Comparison

> **Evidence Discipline:** All findings below distinguish **static implementation evidence** (code read directly from files) from **test-verified behavior** (assertions observed in test files; no tests were executed against live databases per audit rule 10).

---

## 1. Test Suite Comparison (Static Inventory)

| Layer / App | Project A Test Methods (Files) | Project B Test Methods (Files) | Comparative Test Strength |
|---|---:|---:|---|
| `members` | **153** (11 files) | **45** (1 file) | **A:** Broad security/charter/i18n/OTP/CSRF/Admin/DB-URL/check suite. **B:** Covers OTP, roles, org-units, memberships, group sync. |
| `task_management` | **35** (3 files, 506 LOC) | **104** (16 files, **7,159 LOC**) | **B is 14× deeper by LOC and 3× by test count:** includes multithreaded `TransactionTestCase` concurrency tests (`test_submission_service.py`, `test_dependency_service.py`, `test_cross_app.py`), raw SQL constraint tests (`test_db_constraints.py`), SQL query-count budget tests (`test_query_counts.py`: ≤4 WO list, ≤6 Del detail, ≤5 My Work, ≤6 Inbox), and static serializer leak audits (`test_ranking_visibility.py`). **A** covers formulas (13), scoring (7), basic workflows (15). |
| `purchasing` | **93** (2 files) | **0** (stub) | A fully tests 2-step approval, batch orders, partial deliveries, close-short, stock/finance hooks, RBAC. |
| `tasks` | **64** (3 files) | **0** (stub) | A fully tests legacy task workflows, blockers, references, permissions. |
| `communication` | **38** (3 files) | **8** (1 file) | A tests Brevo HTTPS, SMTP demo suppression, email topics, reminders; B tests unified notifications & `NotificationLog`/alerts. |
| `projects` | **37** (3 files) | **20** (3 files) | A tests project CRUD, health engine, permissions; B tests project CRUD (9), Phase 9 security (5), Wizard draft/commit (6). |
| `finance` | **33** (1 file) | **8** (1 file) | A tests budgets/expenses/imputation/invoices/sponsors; B tests `BudgetBlock`/`BudgetItem`/contingency/photos. |
| `subsystems` | **18** (2 files) | **23** (4 files) | **B deeper:** API (7), services (7), lifecycle & blueprint cloning (5), cross-module integration (4). |
| `bom` | — | **10** (5 files, 1,113 LOC) | **B-only:** services/permissions, API (w/ query-count budget), PDF/CSV exporters, PDF importer, procurement bridge. |
| `meetings` / `inventory` / `equipment` / `assistant` / `documents` / `discipline` / `ranking` / `reporting` / `engagement` | **169** (11 files across 9 apps) | **0** (all absent or empty stubs) | A has solid API/workflow test coverage across all 9 modules. |
| `telemetry` | **1** (i18n label only) | **0** (stub) | Untested stub in both. |
| **Backend TOTAL** | **621** (39 files) | **218** (31 files) | **A has 2.85× broader app coverage; B has dramatically deeper concurrency/performance/security-isolation tests in `task_management`, `subsystems`, and `bom`.** |
| **Frontend Vitest** | **395** (61 files) | — | Covers all 23 features, `AppShell`, `proxy.ts`, API client/CSRF/refresh, `messages/{fr,en,ar}.json` parity. |
| **Frontend Playwright E2E** | **57** (20 spec files) | — | Real-browser full-stack E2E across 21 features; **0 E2E specs for `/work` (`workflow`) or `/scoring`!** |

---

## 2. Verified Bugs & Logic Defects Found by Static Audit

### In Project A (`backend/` & `scripts/`)
1. **`run_scheduler.py` Sunday Starvation Bug (`backend/apps/communication/management/commands/run_scheduler.py:20,34-54`):** Both `send_deadline_reminders` (daily) and `send_weekly_report` (Sundays) are scheduled at `time(7, 0)`. `min()` breaks ties alphabetically (`"send_deadline_reminders" < "send_weekly_report"`), runs reminders past `07:00:00`, and `next_run()` then pushes `send_weekly_report` to next Sunday — **`send_weekly_report` never runs**.
2. **Superuser Email Takeover via API (`backend/apps/members/access.py:138-142`, `views.py:385-392`):** `PATCH /api/members/<pk>/manage/` allows non-superuser Club Admins to edit a superuser's `email` (unlike `DELETE` and `MemberAdmin`, which explicitly block it).
3. **`MEETING_SCHEDULED` Ignores Mute Preference (`backend/apps/communication/emails.py:24-38` vs `notify.py:195-200`):** `Kind.MEETING_SCHEDULED` is omitted from `TOPICS`, so `wants_email()` treats `topic is None` as `True` and emails mandatory meetings even when `EmailTopic.SESSIONS` is muted.
4. **Latent `ProjectMember` Re-Join Collision (`backend/apps/members/serializers.py:242-250`):** `join_projects()` only checks active `ProjectMember` rows before `bulk_create`, which violates `uq_project_member_project_member` if an ended member is re-added to the same project.
5. **Missing Production Env Template (`scripts/deploy_prod.ps1:40`):** Expects `backend/.env.prod.example`, which does not exist in the repository.
6. **Over-Broad `is_bureau` in `engagement`, `assistant`, and `notify.exclusion_pending` (`engagement/access.py:27-37`, `assistant/views.py:32-35`, `communication/notify.py:439,592-597`):** Uses `is_bureau` / `bureau_members()` (which includes all auto-synced `executive-bureau-member` department heads) instead of `has_bureau_position` (fixed in `discipline/access.py` only).
7. **Minor UI/API Edge Cases:** Admin sees own pending excuse in `/api/meetings/excuses/` despite `can_decide()` rejecting with 403 (`meetings/views.py:405,437`); `GoalViewSet.partial_update` doesn't enforce `status == IN_PROGRESS` on member progress updates (`engagement/views.py:166-176`); `MemberDetailView` doesn't filter `is_active=True` (`members/views.py:486-496`).

### In Project B (`ENPRacingTeam101/backend/`)
1. **Fresh DB Seeding Broken (`apps/members/management/commands/seed_members.py:148,160,175,181,188,194,203` vs `seed_roles.py`):** `seed_members` references role codes `club-member` and `fs-member`, which are absent from Project B's `seed_roles.py` → raises `CommandError` on a fresh database!
2. **Critical Admin Privilege Escalation (`apps/members/services/group_sync_service.py:24-27,102` + `admin.py:8-50`):** `Department Heads` get `is_staff=True` + `change_member` + `add/change_membership` with zero Admin field/queryset guards → instant escalation to `is_superuser=True`.
3. **Scoring Engine Ignores `QualityInput.data_status` (`apps/task_management/services/scoring_service.py:286-292`):** Only checks `qi is None`, scoring deliverables whose `QualityInput` is marked `"incomplete"` or `"requires_correction"`.
4. **Incomplete Submission Prematurely Releases `SUBMITTED` Dependencies (`apps/task_management/services/dependency_service.py:560-568`):** `is_link_satisfied()` checks `prerequisite.status in (SUBMITTED, VALIDATED)`, so an *incomplete* submission (which transitions status to `SUBMITTED`) falsely satisfies the link.
5. **`DependencyReliefInterval` ExclusionConstraint Contradicts Spec §9.10 Case D (`apps/task_management/models/dependency.py:332-338`):** Forbids overlapping dependency relief intervals for the same deliverable at DB level, while `compute_total_relief()` linearly adds `dep_days + blocker_days` without date deduplication.
6. **Client-Trusted `Submission.is_complete` (`apps/task_management/services/submission_service.py:72,160`):** Allows marking a submission complete (freezing FCSS) with empty `evidence=[]`.
7. **Unhandled 500 on Refresh for Deleted/Inactive User (`apps/members/views.py:127`):** `CookieTokenRefreshView` does not catch `AuthenticationFailed` or `ObjectDoesNotExist`.
8. **Stale Groups on `PATCH /api/memberships/<pk>/` (`apps/members/serializers.py:233-260`, `membership_service.py:142-183`):** Allows changing `member_id` without validating against the new member or re-syncing the old member's groups.
9. **BOM Serializer Precision Lag & Bridge Filter Mismatch:** `BomLineWriteSerializer`/`BomCostItemWriteSerializer` (`bom/api/serializers.py:145,236`) cap `unit_cost` at `max_digits=12` despite model `0002` expanding it to `max_digits=16`; `BomProcurementBridgeService.preview()` filters Made cost items to `(M, F)` (`line 100`) while `generate_purchase_requests()` allows `(M, F, T)` (`line 308`).
10. **UTC Date Drift in Scoring & Bureau Sync:** `scoring_service.py:151` uses UTC date instead of `Africa/Algiers`, and `group_sync_service.py:487` uses `timezone.now().date()` (UTC).
11. **Missing `update_last_login()` on OTP Verify (`apps/members/views.py:74-108`).**
12. **Unread/Failed Alert Duplication (`apps/communication/alerts.py`):** If an email fails (`NotificationLog.status=FAILED`), the next cron run retries email AND inserts a duplicate in-app `Notification`.

---

## 3. Code Quality, Architecture Smells, Dead Code & Duplication

| Issue Category | Project A | Project B |
|---|---|---|
| **Duplicate Domain Systems** | **Major:** Coexists `apps.tasks` (wired into 8 apps) AND `apps.task_management` (isolated); coexists `apps.ranking` AND `task_management` `/api/scoring/`. Sidebar shows all 4! | **Minor:** Legacy `apps.tasks` is unmounted; duplicate notification endpoints exist at both `/api/notifications/*` and `/api/task/notifications/*`. |
| **Dead / Orphan Models** | `telemetry.*` (3 models, 0 APIs), `communication.{Announcement, MediaContact}` (0 APIs), `reporting.SavedReport` (0 APIs), `task_management.DeliverableProposal` (written, never read by any view/serializer). | **7 entire unrouted stub apps** (`documents`, `equipment`, `inventory`, `purchasing`, `reporting`, `tasks`, `telemetry`); **3 orphan finance models** (`Budget`, `Expense`, `Sponsorship`); **2 completely dead `task_management` models** (`WoBudgetRubric` & `DeliverableProposal` — never written or read anywhere in code!); `Announcement` & `MediaContact`. |
| **Circular / Lazy Imports** | 26 inline cross-app imports (mostly `communication/notify.py` and `members/serializers.py`). | 48 inline cross-app imports, PLUS an unsafe class-body `__import__("apps.projects.models", ...)` hack (`members/serializers.py:95`). |
| **Type Safety / API Contract** | Contract-first OpenAPI (`schema.d.ts`), weakened in `workflow`/`scoring` by `OpenApiTypes.OBJECT` forcing **32 `as never` / `as unknown as` casts** in Frontend A. | No OpenAPI schema; hand-maintained `docs-for-frontend/` (17 files) omits `finance`/`members`/`communication`, has stale test count ("129" vs actual 104), and notes inconsistent Decimal JSON serialization (strings vs floats). |
| **Duplicate Enums & Bloat** | `MemberLevel` duplicated in `members` & `subsystems`; `ruff.toml` targets `py312` while Dockerfile uses `3.14-slim`; `frontend/ERP Web App Prototype (Copy)/` leaves **1,057 untracked files** inside `frontend/`. | `MemberLevel` duplicated in `members` & `subsystems`; no `ruff.toml` or CI gate; mixed French hardcoded labels inside an `en-us` backend (`finance` statuses, `subsystems` seed steps, email templates). |
| **Missing Critical Tests** | Needs concurrency/SQL-budget/confidentiality tests for `task_management` and Playwright E2E specs for `/work` & `/scoring`. | Needs security/RBAC tests for Admin escalation, CSRF CORS preflight, OTP anti-enumeration, and `seed_all` on a fresh DB (would have caught `club-member`/`fs-member` bug!). |
