# 07 — Business Logic and Workflows Comparison

> **Scope:** Step-by-step reconstruction and comparison of every business workflow, state machine, validation rule, calculation formula, approval pipeline, transaction/locking strategy, and cross-module side effect across Project A (`backend/`) and Project B (`ENPRacingTeam101/backend/`).

---

## 1. Core Design Pattern: Side Effects & Transactions

- **Zero workflow signals in business apps:** Verified across all apps in both projects that ONLY `apps/members/signals.py` uses Django signals (3 `@receiver` handlers in A for `sync_admins_group` + Bureau sync; 3 `@receiver` handlers in B for `GroupSyncService` + Bureau sync). All domain workflows invoke side effects explicitly inside `@transaction.atomic` blocks.
- **Row-level concurrency locking:**
  - **Project A:** Uses `select_for_update()` on `LoginOTP`, `PurchaseRequest`, `StockItem`, `Budget`, `Equipment`/`EquipmentLoan`, `Member` (warning levels & exclusion confirm), `MeetingAction`, `AssistantSource`, `Deliverable`, and `pg_advisory_xact_lock(hashtext('task_management.dependency_graph'))`.
  - **Project B:** Uses `select_for_update()` across `LoginOTP`, `ProjectWizardDraft` (+ explicit integer `version` optimistic lock → HTTP `409`), `Subsystem` (sorted-ID locking of ancestors in `auto_activate_if_planned`), `BomDocument` (`assert_draft`), `WorkOrder`/`Deliverable` weight pools, `Submission` (concurrent idempotent retry returning `200`), and `pg_advisory_xact_lock(7042001)` + `DependencyLink.select_for_update()` (verified with multithreaded `TransactionTestCase` suites!).

---

## 2. Authentication, Onboarding & Membership Workflows

### 2.1 Passwordless Email OTP Flow
1. **Trigger:** `POST /api/auth/otp/request/` with `{email}`.
2. **Rate limiting & lookup:**
   - **Project A** (`apps/members/services_otp.py:25-86`): Checks IP limit (`20/h` via `BaseThrottle().get_ident` + `NUM_PROXIES`), then computes HMAC-SHA256 of normalized email (`_address_key`) and checks cooldown (`45s`) & hourly quota (`5/h`) **BEFORE** querying `Member`. Always returns generic `200`. Prevents account enumeration.
   - **Project B** (`apps/members/services_otp.py:21-58`): Checks IP limit (using raw `X-Forwarded-For` — spoofable), then queries `Member`, then checks cooldown/quota keyed by `member.id` (**enables account enumeration** via 2nd request returning `429` vs `200`).
3. **Verification:** Both generate a CSPRNG 6-digit code (`secrets.randbelow`), store HMAC-SHA256 (`TTL=300s`, `max_attempts=5`), verify under `select_for_update()` with atomic `F("attempts")+1` committed before raising error, invalidate sibling OTPs on success, and issue `access_token` (10m HttpOnly), `refresh_token` (14d HttpOnly, `Path=/api/auth/`), and `csrf_token` (14d JS-readable). Project A updates `last_login`; Project B forgets to call `update_last_login()`.
4. **Refresh & Logout:** Project A's `CookieTokenRefreshView` catches `(TokenError, ValidationError, AuthenticationFailed, ObjectDoesNotExist)` and clears cookies on 401; Project B omits `AuthenticationFailed`/`ObjectDoesNotExist` (500 error if user deleted/deactivated). Project B also exposes password-based `POST /api/auth/login/` returning raw JWT JSON.

### 2.2 Member Onboarding, Org/Role Changes & Charter Enforcement
- **Project A (`apps/members/views.py:324-483`, `rules.py:1-71`, `services.py:11-123`):**
  - Club admins OR department heads (for non-leadership roles in headed units + descendants) call `POST /api/members/add/`.
  - Validates **Charter Art. 13** (preparatory year students `prep_1`/`prep_2` restricted to `dept-media` unless `charter_exception` provided) and **Charter Art. 14** (cannot hold simultaneous active memberships in `dept-projet` subtree and `dept-business-projects`), creates `Member` + primary `Membership` + optional club position + `ProjectMember` rows, triggers `sync_executive_bureau` & `sync_admins_group`, and enqueues localized `send_welcome_email` via `django.tasks` inside `transaction.on_commit()`.
  - Ending a membership (`POST .../end/`) automatically promotes the next active membership (preferring non-governing units) to `is_primary=True`.
  - Deleting a member (`DELETE .../manage/`) hard-deletes if unreferenced, else soft-closes (`is_active=False`, ends memberships/projects).
- **Project B (`apps/members/services/{member,org_unit,role,membership,group_sync}_service.py`):**
  - Strictly `IsSystemAdmin` for all member, org-unit, role, and membership mutations.
  - `OrgUnitService`: Validates `ALLOWED_PARENT_TYPES`, enforces `technical_team` parent = `dept-projet`, detects cycles, blocks deactivation if active child units or open projects exist.
  - `RoleService`: Binds every custom or project-scoped role strictly to one of the **7 fixed predefined `auth.Group`s** (4 operational + 3 ranking), with explicit `grants_executive_bureau` opt-in (default `False` so project/ROV leaders don't leak into Executive Bureau).
  - `MembershipService`: Supports explicit `replace_primary=True` demoting old primary, preserves existing primary on secondary adds, soft-ends on `DELETE`.
  - `GroupSyncService`: Dual-lane live sync (Operational lane priority `Admins > Department Heads > Project Managers > Members` + additive Ranking lane `Ranking Admins / Config / Publish`), triggered on `Member`, `Membership`, `Role`, and `ProjectMember` mutations.

---

## 3. Project Lifecycle & Dual-Path Creation Wizard (`projects`)

### 3.1 Project Creation & Hierarchy
- **Project A (`apps/projects/serializers.py:26-167`, `health.py:1-53`):**
  - Flat `Project` creation by Club Admins or Unit Leaders (leaders restricted to headed units, cannot name PM).
  - Validates unique `key` (`[A-Z0-9]{2,10}`, rejecting `P\d+`).
  - `give_manager_role()`: If named `project_manager` lacks a `can_be_project_manager=True` membership, atomically assigns `project-manager` role in `project.org_unit` (or ancestor/fallback `dept-projet`) and runs Charter Art. 13/14 validation.
  - Computes live `ProjectHealth` (`planning`/`on_track`/`at_risk`/`on_hold`/`completed`) from `apps.tasks`: an active project becomes `at_risk` if `tasks_overdue > 0`, `tasks_blocked > 0`, or `(done% + 15) < elapsed_calendar%`.
- **Project B (`apps/projects/services/{project,project_member,wizard}_service.py`):**
  - Enforces 4-kind hierarchy invariants (`club`, `technical_program` → `technical_part`, `technical_standalone` 1:1 with dedicated `technical_team` under `dept-projet`).
  - Mandatory active `project_manager` on creation and activation (`planned → active`); safe delete inspects `sub_projects`, `subsystems`, `tasks`, `work_orders` and returns structured `400 {detail, blocking_relations}`.
  - Scoped `ProjectMember` CRUD with atomic PM swap (`replace_project_manager=True`, admin-only), keeping `Project.project_manager` and `GroupSyncService` in sync.
  - **Dual-Path Wizard (`ProjectWizardDraft`, 2,505 LOC):**
    1. `GET /wizard/bootstrap/` loads full catalog (seasons, org tree, blueprints, global lifecycle steps, roles, 7 permission groups).
    2. `POST /wizard/drafts/` opens resumable JSONB draft (`club`: 5 steps; `technical`: 7 steps).
    3. `PATCH /wizard/drafts/<uuid>/steps/<step>/` row-locks draft, checks optimistic `version` (`409` on stale), auto-switches `club <-> technical` if `basics` changes, validates step immediately.
    4. `POST .../check-emails/` checks candidate roster emails against existing `Member`s.
    5. `POST .../validate/` dry-runs full cross-step graph: temp-ID resolution (`tmp-*`), subsystem topological sort + depth `<=3` + cycle detection, anti-privilege-escalation (only superuser/Board Admin creates/assigns Club Admin), ranking-group isolation, single mandatory PM, and department membership coverage for every subsystem assignee.
    6. `POST .../commit/` (`Idempotency-Key` supported → `201` fresh, `200` replay, `409` key mismatch) executes **11 ordered phases inside one `@transaction.atomic`**: C1 OrgUnits → C2 Invite new Members (`on_commit` emails) → C3 Project → C4 `ProjectDepartment`s → C5 Roles → C6 Memberships + `head_member` → C7/C8 Blueprint clone + new Subsystems & custom lifecycles → C9 `ProjectMember` + `MemberSubsystem` → C9b Operational notifications → C10 `GroupSyncService` → C11 Mark draft `committed` with `temp_id_map`.

---

## 4. Subsystems & Lifecycle Progression (`subsystems`)

- **Project A (`apps/subsystems/views.py`, `serializers.py`):**
  - Read-only subsystem list + `PATCH /subsystems/<id>/` (`status` only, no history) + `PATCH /subsystems/<id>/steps/<step_id>/`.
  - Global `LifecycleStep` list filtered by `applies_to_ic`/`applies_to_ev`.
  - Validation gate (`waiting_for()`): steps after an incomplete `requires_validation=True` step cannot be ticked; non-validation steps may be ticked out of order.
  - **Auto-request side effect:** Completing all steps prior to a validation step automatically sends `VALIDATION_REQUESTED` to `unit_leaders(subsystem.org_unit)`; ticking the validation step sends `VALIDATION_SIGNED` to subsystem members + PM.
- **Project B (`apps/subsystems/services/{subsystem,lifecycle,member_subsystem}_service.py`):**
  - **Strict `owning_technical_team()` isolation** (FS vs ROV) across CRUD, org-unit moves, status changes, lifecycle editing, and assignments.
  - **Status State Machine & Auto-Activation:** Manual `POST /status/` records immutable `SubsystemStatusHistory(source=MANUAL)`. Activating a linked `WorkOrder`, starting a `Deliverable`, assigning an engineer, or ticking a lifecycle step calls `auto_activate_if_planned()` — locking subsystem + ancestors in sorted ID order, transitioning ONLY `planned → active` (never overwriting `blocked`/`complete`), and logging `SubsystemStatusHistory`.
  - **Per-Subsystem Lifecycle (`SubsystemStepProgress`):** Each subsystem owns its ordered sequence (`step_order 1..N`) mixing global catalog steps and project-private custom steps (`PUT /steps/`, `POST /steps/custom/`) with per-row `is_validation_step_override`.
  - **Strict Sequential Toggle & Rollback:** Step `k` can only be checked if steps `1..k-1` are complete, and can only be unchecked if step `k+1` is incomplete. Validation steps strictly require `can_manage_subsystem_dept`; validating notifies assigned engineers (note: does NOT send pre-validation `VALIDATION_REQUESTED` to leaders like A).
  - **Blueprint Cloning (`POST /clone-blueprint/`):** Topologically clones subsystems, department mappings, custom project steps, and optionally eligible active members from a source season/project to a target project.
  - **Engineer Assignments & Atomic Transition:** Enforces active `Membership` in `subsystem.org_unit`, syncs `Membership.subsystem` home pointer, supports atomic `/assignments/<pk>/transition/` across departments, and reconstructs historical `subsystem_status_at_end` from `SubsystemStatusHistory` in O(1) queries.

---

## 5. Bill of Materials & Procurement Bridge (`bom` — Project B Only)

1. **4-Level Hierarchy:** `BomDocument` (`r1, r2...`) → `BomSection` (e.g., 9 FSUK systems) → `BomAssembly` (`0001`, optional `owner_org_unit`/`subsystem`) → `BomLine` (`BR-0005-001`, Bought `'b'` or Made `'m'`) → `BomCostItem` (`EN-0032-002-0011`, P/M/F/T inputs per **1 unit** of parent Made part).
2. **Draft-Locking & RBAC:** Every mutation calls `assert_draft()` (`select_for_update` on `BomDocument`, rejecting if `status != 'draft'`). 4-tier RBAC scopes writes down to subsystem-assigned engineers (`BomContributor`) for lines/cost-items and department heads (`BomDeptEditor`) for assemblies.
3. **Exact 6-dp `Decimal` Rollup Engine (`calculation_service.py`):**
   - For Made (`'m'`) lines: `ci.extended_cost = ci.qty * (ci.unit_cost or 0)`; `line.unit_cost = sum(ci.extended_cost)` (or `None` if no child priced); `line.extended_cost = line.qty * (line.unit_cost or 0)`. Same for `carbon_kg`. Cascades upward to `BomAssembly` → `BomSection` → `BomDocument` (zero intermediate rounding).
   - Made parts forbid manual `unit_cost`/`unit_carbon_kg`; Bought parts forbid `BomCostItem`s; switching `m → b` blocked while cost items exist.
4. **Approval & Immutable Versioning (`workflow_service.py`):**
   - `draft → in_review` (`submit`) → notifies PM, parent PM, owning team admins.
   - `in_review → approved` (`approve`) → atomically transitions prior `approved` revision of same `(project, code)` to `superseded`, permanently locks revision, logs `BomApprovalLog`, notifies author/submitter.
   - `in_review → draft` (`request_changes`, mandatory comment).
   - `approved|superseded → draft r{N+1}` (`create_revision`) → deep-clones all 4 levels via `BomService.clone_tree()`.
5. **Completeness & Exporters/Importer:**
   - `check_completeness()` audits unpriced bought/made/cost-item rows, empty Made parts, `needs_review` flags, and FS cover metadata (`car_number`, `university`, `team_name`).
   - Renders FSUK Cost Report PDF (cover photo + logo + 9-system 6-dp summary + 12-col `LongTable`), adaptive Generic PDF, and 21-col UTF-8-BOM CSV.
   - `PdfImportService` (`import_fs_bom_pdf`) uses coordinate-exact `pypdf` 12-column extraction into `r1 draft`, preserving missing values as `None` + `needs_review=True` and reconciling against cover totals.
6. **Procurement Bridge (`procurement_bridge_service.py`):**
   - `preview()` aggregates live `inventory.StockItem.quantity_available` and open `purchasing.PurchaseRequest`s to compute `recommended_order_qty = max(0, ceil(required - stock - open_pr))`.
   - `generate_purchase_requests()` auto-creates missing `purchasing.Part`s and creates `PurchaseRequest` rows linked via mutually exclusive `bom_line` or `bom_cost_item` FK (`ck_pr_single_bom_source`). *(Consolidation note: must be adapted to Project A's 2-step approval statuses `a_valider_chef`/`a_valider_operations` and `org_unit`.)*

---

## 6. Work Orders, Deliverables, Dependencies, Blockers, Reviews & FCSS Scoring (`task_management`)

### 6.1 Work Order & Deliverable Lifecycle Divergences
| Workflow Step | Project A (`services/work_orders.py`, `deliverables.py`) | Project B (`services/work_order_service.py`, `deliverable_service.py`) |
|---|---|---|
| **Proposal creation** | Supports draft (`submit=False`) → `submit-proposal` → `pending_review`; stores `proposal_original` JSON & `DeliverableProposal`; hides unapproved proposals from other members. | Immediately `pending_review`; `DeliverableProposal` table unused; **exposes pending/rejected proposals to all members**; enforces mandatory `subsystem` for multi-subsystem FS engineers. |
| **Activation & locking** | Accepts `draft → active` directly (skipping `planning`); **soft post-activation lock** (allows editing WO `budget_tier`, Deliverable weights, acceptance criteria, and dates after activation if `reason` provided, refreshing `DeliverableWeightSnapshot`). | Strict `draft → planning → active`; **hard post-activation lock** (blocks creating/proposing deliverables, editing `budget_tier`, weights, or dates once `wo.is_locked`); freezes `DeliverableWeightSnapshot` and auto-activates linked `planned` subsystems. |
| **Deliverable start / resume** | Single `start` handles `ready` & `revision_requested`; **permits starting while `dep_state == waiting`** (for independent work). | Separate `start` (`ready`) and `resume` (`revision_requested`); **hard-blocks `start` if `dep_state == waiting`**; requires `weight > 0` on `mark_ready`. |
| **Deliverable cancel & WO cancel** | Blocks cancelling `submitted`/`validated` deliverables; WO `cancel` cascades to all non-validated deliverables & cancels dependency links. | Allows cancelling even `validated` deliverables (marking `ScoreSnapshot.is_superseded=True`) & triggers `try_auto_complete` on WO; WO `cancel` **does NOT cascade** to child deliverables. |
| **WO completion & deliverable reopen** | Auto-completes via `follow_deliverables()` (no manual endpoint); reopening a `validated` deliverable moves `completed` WO back to `in_progress` and cancels outgoing prerequisite links. | Supports BOTH explicit `POST /complete/` and `try_auto_complete()`; **completed WO is terminal** (blocks reopening deliverables). |
| **Budget rubric (`WoBudgetRubric`)** | Formula `0.35E + 0.30C + 0.20U + 0.15R` persisted to `WoBudgetRubric` + `RankingAuditLog`. | Same formula, **stateless read-only endpoint** (`WoBudgetRubric` model dead/unused). |
| **Assignments & FCSS freeze** | Allows operational assign/unassign after FCSS (credit stays frozen in `FcssMember`). | **Hard-blocks `assign()` and `unassign()`** once `FirstCompleteSubmissionSnapshot` exists; enforces mandatory subsystem selection. |

### 6.2 Dependency Engine, Relief Intervals & Blockers Divergences
- **Release semantics:** Project A uses a **permanent sticky latch** (`DependencyLink.released_at`), checking `FirstCompleteSubmissionSnapshot` for `SUBMITTED` condition. Project B re-evaluates `is_link_satisfied()` live (so uncompleting a milestone or reopening a prerequisite flips `dep_state` back to `waiting`, and an **incomplete** submission moving status to `SUBMITTED` prematurely satisfies `SUBMITTED` links!). Project B adds `DependencyMilestoneRelease` (1:1 verified milestone record) and `{add, remove, change}` `DependencyProposal` actions (A supports `add` only).
- **Relief intervals (`ReliefInterval` in A vs `DependencyReliefInterval` in B):**
  - **Project A:** Unified table for dependency OR blocker relief; assigned members or Heads claim → Head approves (`team_ready` + `directly_prevented` required, `end <= club_day(released_at)`) or rejects; **overlapping approved intervals allowed in DB** and merged via sweep-line date union (`formulas.union_days`) across BOTH dependencies and blockers (compliant with Spec §9.10 Case D).
  - **Project B:** Dependency-only table with PostgreSQL `GeneratedField(daterange)` + `ExclusionConstraint(ex_dri_no_overlap)` which **forbids storing two overlapping dependency relief intervals for the same deliverable** (contradicting Spec §9.10 Case D!). Head-only propose → approve (no member claim, no reject workflow). Non-dependency blocker relief is stored as integer `BlockerValidation.relief_days` and added linearly (`dep_days + blocker_days`) without date deduplication.
- **Blockers:** Project A uses explicit `BlockerImpact` (`none`/`partial`/`full`) to derive `execution_state`, stores `previous` recurrence FK & `responsible_unit`/`resolver` on `Blocker`, and lets reporters edit/cancel open blockers. Project B derives `execution_state` solely from `severity == critical`, adds dedicated `BlockerResolution` (1:1) + standalone `POST/DELETE /blockers/<id>/involvement/` endpoints, and restricts edit/cancel strictly to Heads.

### 6.3 Submissions, Reviews & FCSS Scoring Math Divergences
- **Submission completeness:** Project A computes `is_complete = bool(evidence) and declares_complete` on the backend; Project B accepts client-supplied `is_complete=True` even with empty `evidence=[]`. Project B adds concurrent idempotent retry handling (returning HTTP `200` on duplicate submission).
- **Review attribution & quality entry:** Both enforce reviewer independence (`Assignment(is_contributor=True)` blocked even after unassignment). Project A hides `raw_quality` from Heads (Club Admins only) and exposes `is_attributable`/`attribution_reason` to Members; Project B allows independent Dept Heads to enter `raw_quality` inline during review and **structurally hides** `is_attributable`/`attribution_reason` from Members.
- **Exact FCSS Scoring Formula Differences (CRITICAL):**
  1. **Revision round escalation index $i$:** When a non-attributable revision precedes an attributable one (`[(critical, False), (minor, True)]`), **Project A** counts ALL rounds (`i=2 → e_2=1.25 → P=0.0250`), while **Project B** counts ONLY attributable rounds (`i=1 → e_1=1.00 → P=0.0200`).
  2. **Intermediate rounding:** Project A quantizes `P_rev`, `Q_f`, `E_d`, and `share` at every stage (`0.0001`, `ROUND_HALF_UP`); Project B preserves unrounded `Decimal` until final `earned_each`.
  3. **Submission date timezone:** Project A converts `first_submitted_at` to `Africa/Algiers`; Project B uses `UTC` (changing calendar days between 23:00–23:59 UTC).
  4. **Zero-duration late submission ($D = S$):** Project A uses `tf_late_over50 = 0.200`; Project B uses `tf_no_submit = 0.000`.
  5. **`QualityInput.data_status` gating:** Project A skips `incomplete`/`requires_correction` with a warning; **Project B does not check `data_status` and scores incomplete/correction-flagged inputs!**
  6. **Governance & reproducibility:** Project A enforces `WORK_SCORING_FIRST_YEAR=2026`, puts `penalty_round_cap` on `FormulaVersion`, adds `CalculationRun.publish()` + structured `issues` JSON + 5 extra reproducibility fields on `ScoreSnapshot`, and uses competition tie ranking (`1, 2, 2, 4`) vs B's sequential ranking (`1, 2, 3, 4`). Project B exposes read-only `/api/ranking/inputs/time/` and `/api/ranking/scoring-config/` and runs per-deliverable transactions (partial success allowed) vs A's single all-or-nothing run transaction.

---

## 7. Legacy Tasks (`apps/tasks`) & Monthly Club Ranking (`apps/ranking`) — Project A Operational Backbone

- **`apps/tasks` (Project A only — B is unmounted stub):** 5-state lifecycle (`planned → in_progress → submitted → validated | needs_revision`). Starting a scored task requires `points (1..5)`, `start_date`, `due_date`, locks estimates, and snapshots `initial_due_date`. Submitting requires a `TaskLink`. Validated blockers freeze overdue status and automatically shift `task.due_date` forward on resolution; blocker lateness uses Algerian workdays (`>2` days excluding Fri/Sat). Drives `projects.health`, `reporting.health`, `reporting.reports`, `meetings.action_to_task`, `inventory.StockMovement`, `engagement.sheet`, and `apps.ranking`.
- **`apps/ranking` (Project A only):** Transparent monthly evaluation (`Final = 0.55 Delivery + 0.15 Presence + 0.15 Reliability + 0.15 Team`), rolling 3-month average → Categories A–E (`A ≥ 85` requires `Load ≥ 60`). Delivery weights `0.70 Performance + 0.30 Load` (normalized to dept/team median); Presence pulls `meetings.scores.presence_score`; Reliability averages weekly `TaskEvent` update rate + blocker-capped `communication_mark`; Team combines validated `ContributionPoint`s, workshop/event assessments, logistics & evidenced effort bonuses. Published monthly by Team Manager (`RankingPublication` + `MonthlyScore`).

---

## 8. Finance, Purchasing, Inventory, Workshop, Documents, Reporting & Governance Workflows

### 8.1 `finance` (Orthogonal Workflows)
- **Project A (Accounting):** Fiscal year starts Sept 1 (`FINANCE_YEAR_START_MONTH=9`). `Budget` tracks `allocated`, `spent` (`Sum(expenses)`), and `committed` (`Sum(EN_COMMANDE POs)` climbed up `OrgUnit.parent` via `Imputation`). PO delivery in `purchasing` atomically creates `Expense(category=PURCHASE, budget=imputed_or_None)`. Crossing `spent > allocated` locks `Budget` and fires one-time `budget_exceeded` alert to unit leaders + Treasurer + Admins. PO-linked expenses allow only `budget` imputation and one-time `Invoice` creation. `Sponsorship` auto-stamps/clears `confirmed_at` and masks sponsor contacts from non-Operations/non-Admins.
- **Project B (Workbook Budget Planner):** `BudgetBlock` (`fs_ic_ev`, `mate_rov` with 15% `contingency_rate`) + `BudgetItem` (server-computed `total_cost = qty * unit_price + delivery_fee`, `status_normalizer.py` mapping 22 French Excel strings, exact 10-cell Excel 2027 parity, Pillow-verified JPEG/PNG/WEBP <=5MB photos). Seeded via `seed_budget` (`BudgetXlsxImporter`) + `cache_photos`, and consumed at seed time by `bom/seed_project_boms`.

### 8.2 `purchasing` & `inventory` (Project A Complete; Project B BOM Bridge Only)
- **Project A Purchasing:** Row-locked (`409` on stale state) 2-step approval (`a_valider_chef` → `a_valider_operations` → `a_commander`, auto-skipping steps already authorized for the submitter/approver), `OrderBatch` grouping 2–50 requests with exact proportional `ROUND_DOWN` + remainder-centime delivery/customs splitting, multi-currency POs (`DZD`/`EUR`/`USD`/`GBP`/`CNY`) computing `total_price_dzd`, partial receptions (`POST .../receive/` immediately crediting `inventory.movements.record(..., IN)`), and `close-order` (billing only `quantity_received` and triggering `finance.budgets.record_delivery()`).
- **Project A Inventory:** Strict ledger invariant (`movements.py:record()` under `select_for_update`, rejecting negative stock, Admin read-only guards), `take` (`OUT`), `add` (`IN`), `count` (`ADJUSTMENT`), and one-time `stock_low` alert when quantity crosses `<= min_threshold` (via exit OR raising threshold).

### 8.3 `equipment`, `documents`, `reporting` (Project A Complete; Project B Stubs)
- **Equipment (A):** `btree_gist` `ExclusionConstraint` preventing overlapping reservations (`15m` grace, `7d` max), `EquipmentCertification` gate (granted/revoked ONLY by Workshop Lead or Admin), out-of-workshop `EquipmentLoan` (single `OUT` per item, blocked by upcoming reservations; returning `damaged` moves equipment to `MAINTENANCE`), and setting `maintenance`/`out_of_service` auto-cancels upcoming reservations with email notification.
- **Documents (A):** Pivoted to Google Drive `link` versions (`DocumentVersion`, auto-approved per D-020) while retaining authenticated streaming downloads (`X-Content-Type-Options: nosniff`) for legacy uploaded files, folder grouping `(unit, project, season)`, `LessonLearned`, and unit/project-scoped visibility.
- **Reporting (A):** 9-KPI traffic-light health engine, 8 early-warning detectors, 14d/7d member activity classification, weekly/monthly bilingual ReportLab PDF & OpenPyXL XLSX exports, and `send_weekly_report` (starved by `run_scheduler.py` Sunday tie-break bug!).

### 8.4 Project A Governance & AI Modules (`meetings`, `discipline`, `engagement`, `assistant`)
- **Meetings:** Org-unit + `invited_units` descendant invitations (excluding alumni), start-time lock on schedule/mandatory flags, 15m-before self check-in (`<=10m` present else late), organiser confirmation marking pending → absent, 7-day excuse requests decided by Team Manager (never own), weighted presence score (`is_critical` ×2), minutes publishing (notifies once), and atomic `action_to_task` into `apps.tasks`.
- **Discipline (Charter Art. 27–28):** Invisible `Report` → dismiss or issue row-locked `MemberWarning` (levels 1–3 per Sept 1 season). Level 2 auto-creates a `Meeting(kind=COUNCIL)` inviting member/issuer/TM/PM/unit leaders; Level 3 auto-creates pending `Exclusion` (`uq_exclusion_one_pending`). Cancelling a warning auto-abandons linked/3rd-warning pending exclusions. Confirmation enforces a **two-person rule** for non-admin Bureau members, deactivates member, ends memberships, syncs Bureau, and calls `revoke_rights()`. Emails are unmutable (`ALWAYS_EMAILED`).
- **Engagement:** Season `Objective`s (head sets/assesses, member updates progress/note), `Training` wishes → planned (`Meeting(kind=TRAINING)`) → followed, monthly `VolunteeringActivity` (Art. 21, non-participant head validation + 20th-of-month reminders), 360° member sheet, and Charter Art. 13/14 audit.
- **Assistant (Ollama + pgvector RAG):** Ingests PDF (with `pypdf` 500MB limit override + `qwen2.5vl:7b` Vision OCR on scanned `<40`-char pages), DOCX (stdlib `zipfile`/XML), TXT/MD, and images in a daemon thread (`select_for_update` + `close_old_connections`), chunks into 1000/150-overlap passages embedded via `bge-m3` (`1024`-dim `VectorField`), retrieves top-8 via `CosineDistance`, and answers via `qwen2.5:7b` with grounded `[n]` citations into strictly private per-member `Conversation`s.
