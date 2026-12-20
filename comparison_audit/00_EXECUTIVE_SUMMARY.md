# 00 — Executive Summary: ENP Racing Team Codebase Comparison & Technical Audit

> **Audit Mode:** Strictly read-only engineering audit. Zero existing source files modified, zero Git operations performed, zero databases altered, zero secrets exposed.
>
> **Confirmed Project Roots:**
> - **Project A (Main Integrated Project):** `c:\Users\pc\enpracingteam\` (`backend/`, `frontend/`, `website/`, `scripts/`, `deploy/`)
> - **Project B (Your Backend Project):** `c:\Users\pc\enpracingteam\ENPRacingTeam101\` (`backend/`, `docs-for-frontend/`, `documentation/`)

---

## 1. Headline Numbers at a Glance

| Metric | Project A (`main`) | Project B (`ENPRacingTeam101`) | Key Insight |
|---|---:|---:|---|
| **Django Apps** | **18** (17 with REST APIs; `telemetry` unrouted) | **14** (8 with REST APIs; 7 unrouted model stubs) | 13 shared apps, 5 A-only (`assistant`, `discipline`, `engagement`, `meetings`, `ranking`), 1 B-only (`bom`) |
| **Backend Non-Migration LOC** | ~40,559 lines | **~59,651 lines** | Project B's backend is **1.47× larger**, concentrated in 7 deeply engineered apps |
| **Concrete DB Models (Tables)** | **98** (26 exclusive to A) | **87** (15 exclusive to B) | 72 matched models (incl. 1 renamed pair: `ReliefInterval` ↔ `DependencyReliefInterval`) |
| **Explicit Model Fields** | **958** | **834** | **1,201** field-level comparisons audited with zero omissions |
| **Migration Files** | **83** | **55** | Diverged on 10 shared apps (`members` after `0010`; `task_management` independent `0001`) |
| **REST API Footprint** | 82 router/path entries → **239 OpenAPI paths** | **168 URL patterns** (~245 HTTP operations) | **2 critical URL collisions:** `/api/finance/summary/` and `/api/ranking/` |
| **Backend Tests** | **621** tests (all 18 apps) | **218** tests (**104 / 7,159L** in `task_management`!) | A has 2.85× broader coverage; B has 14× deeper `task_management` concurrency/SQL-budget/leak tests |
| **Frontend & Extra Assets** | Next.js 16 (23 features, 72 pages, 395 Vitest + 57 Playwright E2E), `fr`/`en`/`ar` RTL, 3D `website/`, prod Docker/Caddy | None (`docs-for-frontend/` 17 Markdown guides) | Frontend A consumes **230/239** Backend A OpenAPI paths; incompatible with Backend B as-is |

---

## 2. The Bottom Line: What Each Project Brings to the Table

The two projects share a common ancestry up to ~October 2026 (`members.0010_loginotp`), after which they evolved into **highly complementary halves of one world-class Formula Student ERP**:

### What YOU Built in Project B (`ENPRacingTeam101`) That Is Missing, Simplified, or Less Developed in Project A
1. **Complete Bill of Materials (`apps.bom` — 8,568 LOC, 8 models, 22 routes):** 100% absent from Project A. Full 4-level BOM (`BomTemplate`, `BomRateCatalogItem`, `BomDocument` `r1/r2...`, `BomSection`, `BomAssembly`, `BomLine` Bought/Made, `BomCostItem` P/M/F/T, `BomApprovalLog`), 6-dp `Decimal` rollup engine, 4-tier subtree-scoped RBAC, immutable approval & revisioning, completeness audit, live stock/PR procurement bridge (`purchasing.0003`), FSUK Cost Report PDF + Generic PDF + CSV exporters, and coordinate-exact 12-column `pypdf` PDF importer.
2. **Deeply Engineered `subsystems` (7,900 LOC vs A's 747 LOC):** Full Subsystem CRUD, nested `/tree/`, depth `<=3` & cycle checks, immutable `SubsystemStatusHistory`, `auto_activate_if_planned()`, subsystem-owned customizable lifecycles (`SubsystemStepProgress.step_order` + project-private `LifecycleStep`s + strict sequential toggle/rollback), cross-project blueprint cloning, `MemberSubsystem` atomic transitions & historical `subsystem_status_at_end`, and strict `owning_technical_team()` (FS vs ROV) isolation.
3. **Deeply Engineered `projects` (7,881 LOC vs A's 1,937 LOC):** 4-kind program/part/standalone hierarchy (`fs-2027` → `ic-2027`/`ev-2027`, `rov-2027`), scoped `ProjectMember` CRUD with atomic PM swap, safe `DELETE` reporting blocking relations, and a **2,505-LOC resumable Dual-Path Project Creation Wizard** (`ProjectWizardDraft`) with optimistic locking (`409`), dry-run cross-step validation, and 11-phase atomic idempotent commit.
4. **3.4× Deeper `task_management` Services, Integration & Tests (23,731 LOC vs A's 6,896 LOC):** Deep `subsystems` & `LifecycleStep` coupling (`WorkOrder.subsystem`, `Deliverable.{subsystem, lifecycle_step}`, mandatory subsystem rule, auto-activation), `TECHNICAL_PROGRAM` progress rollups, 3-tier non-leadership Ranking roles (`ranking-admin`/`config`/`publish`) + strict non-`is_staff` Head scoping + structurally separate `*Member*` vs `*Head*` serializers (hiding `is_attributable`/`attribution_reason`), hard post-activation & FCSS freezes, `DependencyMilestoneRelease`, `DependencyProposal` `add`/`remove`/`change`, `BlockerResolution` + `/involvement/` API, idempotent concurrent submission handling, 23-event HTML/TXT email notifications (`FORBIDDEN_RANKING_TERMS` guard) + `NotificationLog` + scheduled J-3/J-1 & capped late deliverable alerts (`send_deliverable_alerts`), and 7,159 lines of concurrency/SQL-budget/constraint/confidentiality tests.
5. **Workbook-Backed 2027 Procurement Budget Planner (`finance`):** `BudgetBlock` (FS vs ROV 15% contingency) & `BudgetItem` with exact 10-cell Excel 2027 parity, 22-variant French status normalizer, server-computed totals, Pillow-verified photo uploads, `seed_budget`, and `cache_photos`.
6. **Generic Technical-Team Org & Role/Membership Administration (`members`):** `technical_team`/`technical_department` org types (`rov-team`), full OrgUnit/Role/Membership CRUD APIs, 7 fixed predefined `auth.Group`s with live dual-lane `GroupSyncService`, `Role.grants_executive_bureau` opt-in, rich directory filtering/search/slugs, plus cross-app schema bridges (`Supplier.{partner_since, categories}`, `PurchaseRequest.{bom_line, bom_cost_item}`, `StockItem.unit`, `StockMovement.deliverable`, `Equipment.reference`).

### What Your Friend Built in Project A (`main`) That Is Missing, Simplified, or Vulnerable in Project B
1. **Complete Next.js 16 Trilingual Frontend (`frontend/` — 23 features, 72 pages, `fr`/`en`/`ar` RTL) + `drf-spectacular` OpenAPI pipeline** + 3D `website/` + production `docker-compose.prod.yml` / `Caddyfile` / nightly backups / 12 Windows scripts / `check_all.ps1` CI.
2. **10 Full Production Backend Modules (absent or unrouted stubs in B):**
   - Core ERP: `purchasing` (2-step approval, `OrderBatch`, multi-currency DZD, partial deliveries, `close-order`, Excel importer), `inventory` (atomic `movements.py` ledger & threshold alerts), `equipment` (certifications, loans, week calendar), `documents` (`DocumentVersion`, `LessonLearned`, auth downloads), `reporting` (9-KPI dashboard, 8 warnings, PDF/XLSX exports), and fiscal-year `finance` (`Budget`, `Expense` w/ PO auto-imputation, `Sponsorship`).
   - Governance & AI: `meetings`, `discipline` (Charter Art. 27–28, Council, two-person exclusion), `engagement` (objectives, trainings, volunteering Art. 21, 360° sheet), `assistant` (`pgvector` RAG + Ollama + Vision OCR), plus active legacy `apps.tasks` and transparent monthly `apps.ranking`.
3. **Production Security Hardening Pack (fixing 9 vulnerabilities in B):** Django Admin privilege-escalation guards (`SEC-01`), `CORS_ALLOW_HEADERS` for `x-csrf-token` (`SEC-04`), pre-lookup HMAC anti-enumeration OTP keys (`SEC-05`), `NUM_PROXIES` IP spoofing protection (`SEC-06`), production HTTPS/HSTS + `SECRET_KEY` check + API-gated private media (`SEC-07`), Charter Art. 18 contact PII masking (`SEC-08`), passwordless-only API (`SEC-09`), Charter Art. 13/14 membership rules, `BrevoBackend` + demo-domain suppression + `django.tasks`.
4. **Important `task_management` Correctness Fixes Missing in B:** Persisted `WoBudgetRubric` & `DeliverableProposal` (dead models in B), hidden pending proposals + draft proposals (leaked in B), server-computed `Submission.is_complete` (client-trusted in B), overlapping `ReliefInterval` union complying with Spec §9.10 Case D (blocked by `ex_dri_no_overlap` in B), sticky dependency release checking FCSS (premature incomplete-submission release bug in B), `QualityInput.data_status` gating (**B scores incomplete inputs!**), `Africa/Algiers` submission day (UTC in B), `CalculationRun.publish()`, competition tie ranking, and read-only Django Admin.

---

## 3. Top Critical Risks & Decisions Before Consolidation

1. **Patch Critical Security Findings Immediately:**
   - **Project B (`SEC-01` CRITICAL):** Any Department Head can escalate to `is_superuser=True` in B's Django `/admin/`.
   - **BOTH A & B (`SEC-02` HIGH):** Non-superuser club/system admins can `PATCH` a superuser's `email` via API and take over the account via OTP.
   - **Project B (`SEC-03`–`SEC-07` HIGH/MED):** `IsSystemAdmin` leaks across FS ↔ ROV; missing `x-csrf-token` in `CORS_ALLOW_HEADERS`; OTP email enumeration; `X-Forwarded-For` spoofing; unauthenticated `/media/` serving; `seed_members.py` crashes on fresh DB (`club-member`/`fs-member` missing from `seed_roles.py`).
   - **Project A:** `run_scheduler.py` Sunday 07:00 tie-break starves `send_weekly_report` permanently; `deploy_prod.ps1:40` references missing `backend/.env.prod.example`; `MEETING_SCHEDULED` ignores mute preference.
2. **Resolve 2 Direct API Collisions:**
   - `/api/finance/summary/` → mount Project B's budget planner under `/api/finance/plan/*`.
   - `/api/ranking/` → keep Project A's monthly ranking at `/api/ranking/*` and FCSS scoring at `/api/scoring/*`.
3. **Resolve 6 Business/Math Conflicts in `task_management` (see `14_CONSOLIDATION_AND_MERGE_RECOMMENDATIONS.md` §2 Category 5):**
   - Revision escalation index $i$ (count all rounds vs attributable-only), intermediate rounding & $D=S$ late factor, 3-tier Ranking roles + Dept Head quality entry vs Club Admins only, soft vs hard post-activation/FCSS freezes, long-term retirement of legacy `apps.tasks`, and `pypdf 6.21.4` vs `7.2.0` compatibility.
4. **Never Merge Raw Migration Files:** Keep Project A as the host repository and write **new additive migrations** on top of Project A's existing migration heads in 4 staged phases (detailed in Report `14`).

---

## 4. Audit Report Directory Index (`comparison_audit/`)

| File | Contents |
|---|---|
| [`00_EXECUTIVE_SUMMARY.md`](./00_EXECUTIVE_SUMMARY.md) | This executive briefing, headline metrics, and key findings |
| [`01_PROJECT_ARCHITECTURE.md`](./01_PROJECT_ARCHITECTURE.md) | Directory trees, technology stack matrix, and architectural philosophies |
| [`02_MODULE_BY_MODULE_COMPARISON.md`](./02_MODULE_BY_MODULE_COMPARISON.md) | All 19 apps classified (`Complete`/`Partial`/`Scaffolded`/`Missing`/`Different`) with depth comparison |
| [`03_DATABASE_TABLE_AND_MODEL_COMPARISON.md`](./03_DATABASE_TABLE_AND_MODEL_COMPARISON.md) | Exhaustive table-by-table matrix of all 98 A models & 87 B models |
| [`04_DATABASE_FIELD_LEVEL_COMPARISON.md`](./04_DATABASE_FIELD_LEVEL_COMPARISON.md) | Master index & high-impact field divergence summary linking 4 full field-level volumes (`04a`–`04d`): |
| ↳ [`04a_FIELDS_MEMBERS_PROJECTS_SUBSYSTEMS_COMMUNICATION.md`](./04a_FIELDS_MEMBERS_PROJECTS_SUBSYSTEMS_COMMUNICATION.md) | 18-attribute field-by-field tables for `members`, `projects`, `subsystems`, `communication` |
| ↳ [`04b_FIELDS_TASK_MANAGEMENT_TASKS_RANKING.md`](./04b_FIELDS_TASK_MANAGEMENT_TASKS_RANKING.md) | 18-attribute field-by-field tables for `task_management`, `tasks`, `ranking` |
| ↳ [`04c_FIELDS_BOM_FINANCE_PURCHASING_INVENTORY.md`](./04c_FIELDS_BOM_FINANCE_PURCHASING_INVENTORY.md) | 18-attribute field-by-field tables for `bom`, `finance`, `purchasing`, `inventory` |
| ↳ [`04d_FIELDS_EQUIPMENT_DOCUMENTS_REPORTING_TELEMETRY_AND_A_ONLY.md`](./04d_FIELDS_EQUIPMENT_DOCUMENTS_REPORTING_TELEMETRY_AND_A_ONLY.md) | 18-attribute field-by-field tables for `equipment`, `documents`, `reporting`, `telemetry`, `meetings`, `discipline`, `engagement`, `assistant` |
| [`05_DATABASE_RELATIONSHIPS_AND_CONSTRAINTS.md`](./05_DATABASE_RELATIONSHIPS_AND_CONSTRAINTS.md) | Every FK/O2O/M2M relationship, cross-module coupling matrix, and every constraint/index/Meta option |
| [`06_MIGRATION_COMPARISON.md`](./06_MIGRATION_COMPARISON.md) | Complete side-by-side inventory of all 83 A + 55 B migrations, divergence points, and conflict risks |
| [`07_BUSINESS_LOGIC_AND_WORKFLOWS.md`](./07_BUSINESS_LOGIC_AND_WORKFLOWS.md) | Step-by-step state machines, approval pipelines, calculation formulas, locking, and side effects |
| [`08_API_ENDPOINT_COMPARISON.md`](./08_API_ENDPOINT_COMPARISON.md) | Complete endpoint-by-endpoint matrix across all mounted apps, route collisions, and schema deltas |
| [`09_AUTHENTICATION_AND_PERMISSIONS.md`](./09_AUTHENTICATION_AND_PERMISSIONS.md) | Auth, JWT/OTP/CSRF, RBAC architecture, and 15-item security vulnerability register (`SEC-01`–`SEC-15`) |
| [`10_FRONTEND_BACKEND_COMPATIBILITY.md`](./10_FRONTEND_BACKEND_COMPATIBILITY.md) | All 23 Frontend A features mapped against Backend A & Backend B + UI gaps for B features |
| [`11_INFRASTRUCTURE_AND_DEPENDENCIES.md`](./11_INFRASTRUCTURE_AND_DEPENDENCIES.md) | Packages, DB/Redis/Async/Media/CORS/i18n, Docker, Caddy, scripts, and deployment gaps |
| [`12_TESTING_AND_CODE_QUALITY.md`](./12_TESTING_AND_CODE_QUALITY.md) | Test coverage comparison, 19 verified bugs across A & B, dead models, circular imports, and quality debt |
| [`13_MISSING_FEATURES_AND_IMPLEMENTATION_GAPS.md`](./13_MISSING_FEATURES_AND_IMPLEMENTATION_GAPS.md) | Direct inventory: B-only features, A-only features, and gaps missing from both |
| [`14_CONSOLIDATION_AND_MERGE_RECOMMENDATIONS.md`](./14_CONSOLIDATION_AND_MERGE_RECOMMENDATIONS.md) | 6-category consolidation decisions, 8 policy conflicts (`C-1`–`C-8`), and 4-phase merge roadmap |
| [`15_COMPLETE_DIFFERENCE_INVENTORY.md`](./15_COMPLETE_DIFFERENCE_INVENTORY.md) | Master 33-row cross-referenced difference register (`DIFF-001`–`DIFF-033`) |
