# 13 — Missing Features & Implementation Gaps

> **Core Audit Question Answered Directly:**
> 1. **What exactly did YOU implement in Project B (`ENPRacingTeam101`) that is missing, simplified, incomplete, or implemented differently in Project A (`main`)?**
> 2. **What did your friend implement in Project A (`main`) that is missing, simplified, or vulnerable in Project B (`ENPRacingTeam101`)?**
> 3. **What is still missing from BOTH projects?**

---

## Part 1 — What Project B Implemented That Is Missing, Simplified, or Different in Project A

### 1.1 Entirely Missing in Project A (Zero Equivalent)
1. **Complete Bill of Materials Module (`apps.bom` — 8,568 LOC, 8 models, 22 URL patterns / 31 ops):**
   - `BomTemplate`, `BomRateCatalogItem` (global + project P/M/F/T cost & carbon library), versioned `BomDocument` (`r1, r2...`), `BomSection`, `BomAssembly`, `BomLine` (Bought `'b'` / Made `'m'`), `BomCostItem` (Level-4 P/M/F/T per-unit breakdown), `BomApprovalLog`.
   - Exact 6-dp `Decimal` bottom-up cost & carbon rollup engine (`calculation_service.py`).
   - 4-tier subtree-scoped RBAC (`BomManager`/`BomApprover` → `BomDeptEditor` → `BomContributor` by `MemberSubsystem` → Read).
   - Immutable approval & revision workflow (`draft → in_review → approved → superseded` + `create-revision` cloning).
   - Completeness audit (`GET /api/bom/<pk>/completeness/`), live stock shortage preview (`GET .../procurement-preview/`), and automated `PurchaseRequest` generation (`POST .../generate-purchase-requests/`) linked via `purchasing.0003` (`bom_line` / `bom_cost_item` + `ck_pr_single_bom_source`).
   - IMechE FSUK Cost Report PDF exporter, adaptive Generic PDF exporter, UTF-8-BOM CSV exporter, coordinate-exact 12-column `pypdf` PDF importer (`import_fs_bom_pdf`), and project BOM seeders (`seed_bom_templates`, `seed_project_boms`).
2. **Dual-Path Project Creation Wizard (`ProjectWizardDraft` — 2,505 LOC, 7 endpoints):**
   - Resumable JSONB drafts (`club` 5-step / `technical` 7-step), optimistic locking (`version` → `409`), batch email verification (`check-emails/`), read-only cross-step dry-run validator (temp-ID resolution, subsystem cycle/depth check, anti-privilege-escalation, ranking-group isolation), and 11-phase atomic commit with `Idempotency-Key` and `on_commit` OTP welcome emails.
3. **Technical Program / Sub-Project Hierarchy (`projects`):**
   - `Project.project_kind` (`club`, `technical_program`, `technical_part`, `technical_standalone`), `Project.parent_project` self-FK (`fs-2027` → `ic-2027`/`ev-2027`; `rov-2027` standalone), `ProjectCategory.FORMULA_STUDENT`, strict org-ownership validation, safe `DELETE` returning `blocking_relations`, and parent/child progress & subsystem rollups (preventing double-counting in season averages).
4. **Scoped `ProjectMember` CRUD API & Atomic PM Swap (`projects`):**
   - Multi-role/multi-scope participation (`role_ref`, `scope_type` in `project`/`department`/`subsystem`, `org_unit`, `is_project_manager`, 4 partial unique constraints), full `/api/projects/<pk>/members/` CRUD, and atomic `replace_project_manager=True` swap synced to `GroupSyncService`.
5. **Workbook-Backed 2027 Procurement Budget Planner (`finance` — `BudgetBlock` & `BudgetItem`):**
   - Block-level `contingency_rate` (ROV 15%), `sub_block` (`rov`/`flotteur`/`excellence`), `P1`/`P2` priorities, 22-variant French Excel status normalizer (`status_normalizer.py`), server-computed `total_cost = qty * unit_price + delivery_fee`, exact 10-cell Excel 2027 parity, Pillow-verified JPEG/PNG/WEBP <=5MB photo upload/delete (`BudgetPhotoService`), `seed_budget` XLSX importer, and `cache_photos` command.
6. **Full Subsystem Management, History, Custom Lifecycles, Cloning & Engineer Transitions (`subsystems` — 7,900L vs A's 747L):**
   - Full Subsystem CRUD + nested `/tree/` + bottom-up progress rollup + depth `<=3` & cycle check + safe delete.
   - Immutable `SubsystemStatusHistory` + `POST /status/` + `auto_activate_if_planned()` protecting `blocked`/`complete`.
   - Subsystem-owned customizable lifecycle (`SubsystemStepProgress.step_order`, `is_validation_step_override`, project-private custom `LifecycleStep`s, `PUT /steps/`, `POST /steps/custom/`, global `LifecycleStep` CRUD, strict sequential forward toggle & reverse rollback).
   - Cross-project blueprint cloning (`POST /clone-blueprint/`).
   - Full `MemberSubsystem` CRUD + atomic `/assignments/<pk>/transition/` + `/my-subsystems/` + historical `subsystem_status_at_end` reconstruction + `uq_membersubsystem_active_sub_member`.
7. **Generic Multi-Team Org Structure & Dynamic OrgUnit / Role / Membership / Permission-Group APIs (`members`):**
   - `OrgUnitType.TECHNICAL_TEAM` & `TECHNICAL_DEPARTMENT`, `RoleScope.TECHNICAL_PROJECT`, `owning_technical_team()` subtree isolation (making MATE ROV a first-class technical team rather than a `club_pole`), `OrgUnit.{short_name, head_member, is_system_seeded}` + case-insensitive active-name uniqueness.
   - Full REST APIs for `/api/org-units/` (`POST`/`PATCH`/`?tree=true`/`/<pk>/members/`), `/api/roles/` (catalog + project-scoped custom roles), `/api/memberships/` (with `replace_primary`), `/api/permission-groups/` (7 fixed groups), and rich `/api/members/` search/filter/ordering + slug lookup.
   - Live dual-lane `GroupSyncService` (4 operational + 3 ranking groups synced for all members incl. `code=None` + `Project Managers`) and `Role.grants_executive_bureau` opt-in flag.
   - Seed `--verify` read-only mode & `--prune` preserving admin-created records (`is_system_seeded=False`).
8. **Cross-App Schema Bridges Built in Project B:**
   - `purchasing`: `Supplier.{partner_since, categories}`, `PurchaseRequest.{bom_line, bom_cost_item}` + `ck_pr_single_bom_source`.
   - `inventory`: `StockItem.unit` (`default="pcs"`), `StockMovement.deliverable` FK (`task_management.Deliverable`).
   - `equipment`: `Equipment.reference`.
   - `communication`: `NotificationLog` audit/deduplication ledger, branded HTML+TXT email templates (`templates/emails/`), `send_deliverable_alerts` (J-3/J-1 + capped late warnings with Head CC for `task_management`), and `FORBIDDEN_RANKING_TERMS` guard.

### 1.2 Deeper / Stricter in Project B's `task_management` (vs Simplified/Different in Project A)
1. **Deep `subsystems` & `LifecycleStep` Integration:** `WorkOrder.subsystem`, `Deliverable.{subsystem, lifecycle_step}`, mandatory subsystem selection (`>=2` active incomplete subsystems) / auto-default (`==1`), and auto-activating `planned` subsystems on WO activate / deliverable start / assignment.
2. **3-Tier Isolated Non-Leadership Ranking RBAC & Structural Confidentiality:** Distinct `ranking-admin`, `ranking-config-admin`, `ranking-publish-admin` roles/groups (completely separate from `is_staff`/Bureau), Dept Head own-dept `QualityInput` entry (`IsQualityInputAuthorized`), strict non-`is_staff` Head scoping preventing cross-dept Bureau IDOR, structurally separate `*Member*` vs `*Head*` serializer classes (hiding `is_attributable`/`attribution_reason` from Members), and static/runtime leak-audit tests.
3. **Hard Post-Activation & FCSS Freezes:** Blocks post-activation edits to WO budget, Deliverable weights, dates, new deliverables/proposals, and blocks `assign()`/`unassign()` once FCSS exists.
4. **Additional Domain Models & Endpoints:** `DependencyMilestoneRelease`, `DependencyProposal.action` (`add`/`remove`/`change`), `BlockerResolution` + standalone `POST/DELETE /blockers/<id>/involvement/`, explicit `POST /work-orders/<id>/complete/`, separate `/deliverables/<id>/resume/`, `/work-orders/<id>/history/`, `/deliverables/<id>/assignments/history/`, `/dependencies/<id>/manual-release-audit/`, global `/api/task/activity/`, `/api/ranking/inputs/time/`, `/api/ranking/scoring-config/`, and `/api/ranking/dashboards/department/<id>/`.
5. **Engineering Rigor in Tests & Concurrency:** Idempotent concurrent submission handling (`200` on duplicate), 7,159 lines of `task_management` tests including multithreaded `TransactionTestCase` concurrency tests, SQL query-count budget assertions, and raw SQL constraint/extension tests.

---

## Part 2 — What Project A Implemented That Is Missing, Simplified, or Vulnerable in Project B

### 2.1 Entirely Missing in Project B
1. **Complete Next.js 16 Trilingual Frontend (`frontend/` — 23 features, 72 authenticated pages, 395 Vitest + 57 Playwright E2E tests)** + contract-first `drf-spectacular` OpenAPI pipeline (`/api/schema/`, `/api/docs/`).
2. **Full Operational ERP Backend Modules (5 apps — 86 API ops, 162 tests; stubs in B):**
   - `purchasing` (2-step approval, `OrderBatch` w/ proportional cost splitting, multi-currency DZD conversion, partial deliveries, `close-order`, `PurchaseRequestEvent`, stock & finance hooks, `import_subcontracting_sheet`).
   - `inventory` (atomic `movements.py` ledger, take/add/count, low-stock threshold alerts, Admin read-only guard).
   - `equipment` (`EquipmentCertification` Workshop-Lead-only gate, `EquipmentLoan` lifecycle, week calendar, auto-cancel on maintenance, cost redaction).
   - `documents` (`DocumentVersion` Drive link + authenticated file download, `LessonLearned`, `KnowledgeCategory`, folder grouping, scoped RBAC).
   - `reporting` (9-KPI traffic-light dashboard, 8 early-warning detectors, weekly/monthly bilingual ReportLab PDF & OpenPyXL XLSX exports, `send_weekly_report`).
3. **4 Exclusive Governance & AI Modules (65 API ops, 66 tests; absent from B):**
   - `meetings` (sessions, multi-unit invitations, self check-in, attendance confirmation, 7-day excuses, weighted presence score, minutes, decisions, action-to-task).
   - `discipline` (Charter Art. 27–28 reports, warnings 1–3, auto Council meeting, auto/immediate exclusions, two-person confirm rule, rights revocation, unmutable emails).
   - `engagement` (season objectives, trainings, monthly volunteering Art. 21 + 20th-of-month reminders, 360° member sheet, Charter Art. 13/14 audit).
   - `assistant` (`pgvector` 1024-dim RAG + local Ollama `qwen2.5:7b`/`bge-m3`/`qwen2.5vl:7b`, PDF+Vision OCR, DOCX/Image chunking, strictly private conversations).
4. **Fiscal-Year Accounting & Sponsorships (`finance`):** `Budget` ceilings + committed PO spend + descendant rollups + `budget_exceeded` alerts, `Expense` (PO auto-imputation + `to_impute` queue + `Invoice` creation), `Sponsorship` pipeline with contact redaction, strict need-to-know RBAC, `impute_delivered_orders`.
5. **Active Legacy `apps.tasks` (2,433L) & Transparent Monthly `apps.ranking` (1,613L)** powering cross-module ERP KPIs, project health (`projects/health.py`), and monthly member scores (A–E categories).
6. **Production Ops, Public Showcase & Full i18n:** `fr`/`en`/`ar` RTL localization (`Africa/Algiers`, `MemberLanguageMiddleware`, `.po`/`.mo`), `BrevoBackend` + demo-domain suppression + `django.tasks` + `setup_email`, `EmailTopic` mute prefs, `docker-compose.prod.yml`, `Dockerfile`s, `deploy/Caddyfile`, `backup_loop.sh`, 12 `scripts/*`, `check_all.ps1` CI, `grant_admin`, `e2e_reset`, `seed_demo`, and standalone 3D `website/`.

### 2.2 Security Controls & `task_management` Correctness Present in Project A, Missing/Broken in Project B
1. **Security Hardening Pack (7 fixes missing in B):** Django Admin privilege-escalation guards (`SEC-01`), `CORS_ALLOW_HEADERS` for `x-csrf-token` (`SEC-04`), pre-lookup HMAC anti-enumeration OTP keys (`SEC-05`), `NUM_PROXIES` IP spoofing defense (`SEC-06`), production HTTPS/HSTS + `SECRET_KEY` `members.E001` check + API-gated private media (`SEC-07`), Charter Art. 18 contact PII masking (`SEC-08`), passwordless-only API (`SEC-09`), Charter Art. 13/14 membership rules, `race_number` 1–99 + Alumni self-service, and DB-level `uq_membership_active_member_org_role`.
2. **Department-Head Member Management (`members`):** Scoped `/api/members/add/` & `/api/members/<pk>/manage/*` + safe hard/soft delete.
3. **Important `task_management` Advantages in A Over B:**
   - Persists `WoBudgetRubric`, `DeliverableProposal`, and `WorkOrder.proposal_original` (dead models in B!).
   - Isolates pending/rejected proposal visibility + supports draft proposals (leaked to all members in B!).
   - Server-computed `Submission.is_complete` requiring evidence (client-trusted in B!).
   - Spec-compliant overlapping `ReliefInterval` union (dependency OR blocker) + member claim + Head approve/reject (B's `ExclusionConstraint` blocks Case D!).
   - Permanent sticky dependency release checking `FirstCompleteSubmissionSnapshot` (B has incomplete-submission premature release bug!).
   - Scoring correctness: gates `QualityInput.data_status` (B scores incomplete inputs!), `WORK_SCORING_FIRST_YEAR=2026`, `CalculationRun.publish()` + structured `issues` + 5 reproducibility columns on `ScoreSnapshot`, `FormulaVersion.penalty_round_cap`, `Africa/Algiers` day $A$, competition tie ranking `1,2,2,4`, denormalized `ActivityLog.{work_order, deliverable}`, cascade WO cancel, auto-generated codes, and read-only Django Admin guard.
   - Pre-validation `VALIDATION_REQUESTED` notification in `subsystems` & `ProjectHealth` engine in `projects`.

---

## Part 3 — Gaps Missing From BOTH Projects

1. **`telemetry` module:** 3-model schema stub only — zero ingestion APIs, serializers, views, or dashboards in either A or B.
2. **`communication.Announcement` & `MediaContact` APIs:** Models & Admin only — zero REST endpoints in either A or B.
3. **`reporting.SavedReport` & `purchasing.InvoiceLineItem` APIs:** Models & Admin only — zero REST endpoints in either A or B.
4. **Superuser API Email Takeover Guard (`SEC-02`) & CSRF Check on `/api/auth/{refresh,logout}/` (`SEC-13`):** Missing in BOTH A and B.
5. **Single Unified Task/Reporting Fabric:** Neither project has yet wired `meetings`, `inventory`, `reporting`, `projects.health`, `engagement`, and `apps.ranking` onto `task_management` (A still runs them on legacy `apps.tasks`; B doesn't have those modules built).
6. **Live BOM ↔ Finance Budget Rollup & Finance Excel Export:** Neither project syncs `BomDocument` totals into accounting `Budget`s, exports accounting budgets/edited `BudgetItem` sheets to `.xlsx`, or triggers soft budget-threshold warnings (e.g. 80%) prior to >100% exceedance.
7. **Playwright E2E Tests for `/work` & `/scoring`** (and future `/bom`, `/projects/wizard`, `/finance/plan`).
