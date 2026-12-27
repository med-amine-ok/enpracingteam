# Group 6: Justified Specialized Operational & Governance Capability Lanes

> **Architectural Principle (No Duplicate RBAC Systems):**
> Rather than fragmenting the ERP into 10+ overlapping user groups, our codebase audit confirms **5 specialized operational/governance functions** that exist as genuine ENP Racing Team business requirements and cannot be collapsed into the 5 primary groups without violating least privilege.
> Every lane below is modeled **orthogonally and additively** using existing database entities (`Role.capabilities`, `Project.project_manager` / `ProjectMember.is_project_manager`, and the existing 3 Lane-2 Ranking `auth.Group`s) — **zero hardcoded slugs, zero new role tables, zero privilege bleed across lanes**.

---

## 1. Justification Summary (Why Each Lane Exists in Code)

| Specialized Lane | Existing Business Requirement in Codebase | Why It Must Be Orthogonal (Not Collapsed Into Groups 1–5) | Target Dynamic Mechanism |
|---|---|---|---|
| **6A. Treasurer / Financial Officer** | Manages club accounting (`budgets`, `expenses`, `invoices`), oversees budget plans, and reviews sponsorships (`finance/access.py:55-91`, `seed_roles.py:42`). | Must manage club money **without** receiving System Admin powers (cannot edit roles, org units, members, delete projects, or exclude Superusers!). | `Role.capabilities`: `finance.manage_accounting`, `finance.view_all`, `governance.bureau_position` |
| **6B. Operations & Logistics Staff** *(Operations Lead vs Logistics Coordinator)* | Executes Step-2 PR approval (`Operations Lead`), places/receives purchase orders & batches, manages suppliers, shipping addresses, warehouse stock, equipment loans, and sponsorships (`purchasing/access.py`, `inventory/access.py`, `equipment/access.py`, `finance/access.py`). | `Operations Lead` is a Club Dept Head (Group 2) with club-wide operational custody; `Logistics Coordinator` is a **Regular Member** (Group 5) who fulfills orders/stock/equipment/sponsors **without** leadership or PR approval powers! | `Role.capabilities`: `procurement.approve_operations` (Lead only), `procurement.fulfill`, `sponsorship.manage`, `inventory.manage`, `equipment.manage` |
| **6C. Workshop & Safety Certifier** | Certifies/revokes hazardous machinery qualifications, maintains workshop equipment, approves equipment loans, and manages workshop stock (`equipment/access.py:16-27`, `inventory/access.py:21-26`). | Currently hardcoded to `"manufacturing-workshop-lead"` (an FS Team Board member!). Safety certification & workshop custody must be assignable dynamically without hardcoding a Team Board role AND must NEVER bypass Team Board Ranking Stealth! | `Role.capabilities`: `equipment.certify`, `equipment.manage`, `inventory.manage` |
| **6D. Scoped Project Managers** *(Club PMs & Technical Part PMs)* | Manages execution, team roster, BOM, and subsystem status for a specific Club Project or Technical Part when held by a Regular Member or Dept Head who is NOT on Team Board (`projects/permissions.py:45-70`, `bom/permissions.py:88-96`). | Must manage their own project (+ child Parts if Program PM) **without** becoming a Club Dept Head (fixing the `give_manager_role()` `dept-projet` Head bug!) and without cross-team access. | `Project.project_manager` FK + active `ProjectMember(is_project_manager=True, end_date__isnull=True)` (`Project Managers` Django group, `is_staff=False`) |
| **6E. Confidential Ranking Governance Roles** *(3-Tier Separation: Policy D-3)* | Operates the confidential FCSS Scoring Engine (`Ranking Admins`, `Ranking Config Admins`, `Ranking Publish Admins`) independently of club/team management (`task_management/access.py:9-16`, `group_sync_service.py:101-116`). | Strictly separated by 3-tier SoD (read/audit vs formula config vs run execution/publish) and **isolated from operational authority** (holding a ranking role NEVER grants `is_staff`, `Admins`, or operational edit rights). | Existing Lane-2 `auth.Group`s via `Role.permission_group` (`Ranking Admins`, `Ranking Config Admins`, `Ranking Publish Admins`), assignable ONLY by Superuser |

---

## 2. Detailed Specifications per Specialized Lane

### 6A. Treasurer / Financial Officer
- **Current State (Code-Verified):** `role__code="treasurer"` on `executive-bureau` (`group_sync_service.py:240, 305` gives `Department Heads` group + `is_staff=True`). Currently gets: full Finance Accounting CRUD, Sponsors read (no contacts), Budget Plan CRUD across FS + ROV, **PLUS unintended leaks**: `/api/docs/` & `/admin/` (`is_staff=True`), club-wide Documents download & Lessons edit (`is_bureau`), club-wide Meetings & Councils CRUD (`is_bureau`), club-wide Monthly Ranking read & assess (`bureau_positions`), `/api/scoring/quality-inputs/` (`led_unit_ids`), club-wide Discipline exclusions (can abandon a Club Admin's exclusion!), club-wide Reporting & Assistant sources!
- **Target Permissions & Scope:**
  - **Finance Accounting (`/api/finance/budgets/*`, `/expenses/*`, `/invoice/`):** Full **View, Create, Edit, Manage (audited void instead of hard-delete)** club-wide.
  - **Finance Budget Plan (`/api/finance/plan/*`):** **View** all blocks; **Edit/Manage** budget allocations & financial review status (coordinated with Technical Team Boards).
  - **Finance Sponsorships (`/api/finance/sponsorships/*`):** **View** all sponsorships (amounts, statuses, deliverables) without sponsor contact write privileges (unless also holding `sponsorship.manage`).
  - **Purchasing:** **View** all POs & financial totals club-wide; optional co-sign approval on `dept-operations` PRs to enforce SoD against Operations Lead self-approval!
  - **Reporting:** **View & Export** financial/executive summaries (strictly stripping confidential FCSS/ranking scores unless also authorized).
  - **Explicit Restrictions:** **`is_staff = False`** (no `/admin/`, no `/api/docs/`); **NO** member/role/org-unit management; **NO** Disciplinary exclusions/cancellations; **NO** Meeting CRUD on unrelated units; **NO** Board restricted documents outside Finance; **NO** Ranking/Scoring access unless explicitly granted.
- **UI Visibility:** Finance module full access (Budgets, Expenses + New Expense, Sponsors read-only, Budget Plan); Purchasing read-only financial view; Team Reports (financial sections). Hidden: `/admin/roles`, `/projects/wizard`, `/scoring/*`, `/ranking/*`, `/discipline` exclusions, `/meetings/excuses`.

---

### 6B. Operations & Logistics Staff (`Operations Lead` vs `Logistics Coordinator`)
- **Current State (Code-Verified):** Both `operations-lead` (Club Dept Head) and `logistics-coordinator` (Regular Member!) match `operations_staff()` (`purchasing/access.py:30-43`), granting BOTH: PR creation for any unit, order placement/batches/receiving, supplier CRUD + contacts, shipping addresses, **ALL** inventory CRUD/movements, **ALL** equipment CRUD/maintenance/loan approvals (incl. self-loan!), **ALL** club budgets & expenses read, and **ALL Sponsorship CRUD + sponsor contacts**! Additionally, `operations-lead` auto-approves Step 1 + Step 2 on `dept-operations` PRs (zero second-person check).
- **Target Permissions & Scope:**
  - **Operations Lead (`procurement.approve_operations` + `procurement.fulfill` + `sponsorship.manage` + `inventory.manage` + `equipment.manage` + Group 2 on `dept-operations`):**
    - Step-2 PR approval across club & technical teams (**SoD:** cannot self-approve Step 2 on a PR they authored -> escalates to Treasurer or System Admin!).
    - Full Order/Batch/Receive/Supplier/Shipping management; Sponsorship CRUD + contacts; Inventory CRUD/movements; Equipment CRUD/maintenance/loan approvals (**SoD:** cannot self-approve own loan!).
    - Read-only visibility of budgets relevant to purchasing/fulfillment (no accounting writes).
  - **Logistics Coordinator (`procurement.fulfill` + `inventory.manage` + `equipment.manage` + optional `sponsorship.manage` — Group 5 base):**
    - **NO Step-1 or Step-2 PR approvals**; **NO leadership/member-management powers**; **NO club-wide budget visibility** (only PO fulfillment data needed for ordering/receiving); **NO `is_staff`**.
    - Full Order/Batch/Receive/Supplier/Shipping execution, Stock movements, and Equipment loan/maintenance execution (subject to SoD: cannot approve own loans!).
- **UI Visibility:** Purchasing (Order/Batch/Suppliers tabs + Step-2 approval queue for Operations Lead only), Stock (+ `/stock/new` & movement controls), Workshop (+ `/workshop/loans` & `/workshop/new`, NO Certifications tab), Finance -> Sponsors tab (if `sponsorship.manage`).

---

### 6C. Workshop & Safety Certifier
- **Current State (Code-Verified):** Hardcoded to `WORKSHOP_ROLE = "manufacturing-workshop-lead"` (`equipment/access.py:16`, `inventory/access.py:21`) with global unscoped write access and zero self-certification/self-loan guards.
- **Target Permissions & Scope:**
  - Granted via `Role.capabilities`: `equipment.certify` (+ `equipment.manage`, `inventory.manage`).
  - **Equipment:** Create/Edit equipment, log maintenance (sees `cost`), approve/refuse/return loans (**SoD:** `approver != borrower`), and **Certify / Revoke** member machine certifications (**SoD:** `certifier != target_member`).
  - **Inventory:** Create/Edit stock lines, record manual IN/OUT/ADJUSTMENT counts (immutable `StockMovement` audit trail).
  - **Strict Isolation Rule:** Holding Workshop capabilities on a Team Board role (such as `Manufacturing & Workshop Lead`) **NEVER** grants System Admin privileges and **NEVER** breaches the Team Board Ranking Stealth rule (Group 4C remains `404` stealth on all Ranking/Scoring surfaces!).
- **UI Visibility:** Workshop (+ `/workshop/new`, `/workshop/loans`, Certifications add/revoke controls) and Stock (+ `/stock/new` & movement controls).

---

### 6D. Scoped Project Managers (Club PMs & Technical Part PMs)
- **Current State (Code-Verified):** Assigned via `Project.project_manager` FK or `ProjectMember(is_project_manager=True)` (`Project Managers` Django group, `is_staff=False`).
  - **CRITICAL BUGS TODAY:**
    1. `give_manager_role()` (`project_service.py:31-62`) promotes non-PM-eligible members to **`dept-projet` Head (`HEAD_OF_DEPARTMENT`)**, escaping into ALL of FS & MATE ROV!
    2. `ProjectMemberService` (`project_member_service.py:225`) lets ANY PM assign themselves `ranking-*` or `Department Heads` (`is_staff=True`) via `POST /api/projects/{id}/members/` (`role_ref_id`)!
    3. `LifecycleService.can_configure_subsystem_lifecycle` (`lifecycle_service.py:125`) lets a PM strip `is_validation_step_override=False` on `PUT /api/subsystems/{id}/steps/` to bypass Dept Head validation!
    4. `ProjectView` shows "Clone Blueprint" (`project-view.tsx:456`) and `RateCatalogPage` shows Delete on global rates (`rate-catalog-page.tsx:166`) to PMs who get `403`!
    5. `FinanceAccess.unit_ids` and `is_finance_plan_editor` omit `project.status` checks, granting permanent financial access for completed/cancelled projects!
- **Target Permissions & Scope (`active/planned/on_hold` managed projects ONLY; Program PM rolls down to direct child Parts):**
  - **Projects:** Edit project metadata/status (cannot change `org_unit`, cannot delete, cannot reassign PM); Manage project roster (`POST/PATCH/DELETE /api/projects/{id}/members/` strictly with non-leadership, non-ranking operational roles — cannot designate/swap/demote PM!).
  - **BOM:** Full BOM Manager + Approver (**SoD:** `approver != submitted_by`) + Procurement generation (on `APPROVED` BOMs) + **project-scoped** Rate Catalog ONLY (never global rates!).
  - **Subsystems:** View, update `status`, tick **non-validation** steps, and configure non-validation lifecycle steps (**CANNOT** disable or delete validation gates or assign/unassign engineers).
  - **Tasks (Legacy) & Work:** Full Legacy Task coordinator on own project (not self-assigned); `POST /api/work/projects/{id}/setup/` (validated dept IDs only); Work Order/Deliverable read-only oversight (validation remains with Dept Head / Team Board).
  - **Documents, Purchasing, Discipline:** Upload/edit project documents; Step-1 approve PRs tied to own project; report/issue discipline warnings strictly for active project members on project-related incidents (scoped to `project_members` with `end_date__isnull=True`).
  - **Finance:** Read-only visibility of own project's budget/plan while project is open (`PLANNED`/`ACTIVE`/`ON_HOLD`) — never rival teams!
  - **Explicit Restrictions:** `is_staff = False`; zero OrgUnit/Role/Member-account writes; zero Ranking/Scoring access (unless PM is also a Program's **Team Lead** under Group 4A!).

---

### 6E. Confidential Ranking Governance Roles (3-Tier Isolated Lane — Policy D-3)
- **Current State (Code-Verified):** 3 independent Lane-2 Django `auth.Group`s synced additively via `GroupSyncService` (`group_sync_service.py:101-116`):
  - `Ranking Admins` (`ranking-admin`) — Read-only oversight of scores, time inputs, quality inputs (R/W), dashboards, runs, and audit logs.
  - `Ranking Config Admins` (`ranking-config-admin`) — Create and activate scoring `FormulaVersion`s (`/api/scoring/formula-versions/*`).
  - `Ranking Publish Admins` (`ranking-publish-admin`) — Execute & publish `CalculationRun`s (`/api/scoring/runs/*`).
- **Identified Gaps Today:**
  1. `RunViewSet.rankings` (`scoring_views.py:579-585`) leaks full member/department leaderboards to pure `Ranking Publish Admins` (violating 3-tier SoD), while frontend `runs.tsx:149` & `run-detail.tsx:208` break for pure `Ranking Publish Admins` (calling `GET /formula-versions/` -> `404` and linking to `/scoring/members/[id]` -> `404`).
  2. Non-superuser Club Admins can self-assign all 3 roles via `/api/memberships/`, AND any Project Manager / Team Board member can self-assign all 3 roles via `POST /api/projects/{id}/members/` (`role_ref_id`)!
  3. Non-scoring Club Admins can mutate `Season.scoring_cutoff_at` (`task_management/views.py:154-162`) instead of `Ranking Config Admins`.
  4. Completely disconnected from legacy `apps.ranking` (`/api/ranking/*`).
- **Target Governance Rules:**
  - **Assignment Authority:** Strictly **Superuser-only** via `Membership` (never via `ProjectMember.role_ref`, never via Wizard, never via non-superuser Club Admin or Dept Head!).
  - **Operational Non-Escalation:** Holding any of the 3 Ranking roles grants **ZERO** operational privileges (`is_staff=False`, never grants `Admins` or `Department Heads`, never grants operational edit rights).
  - **Strict 3-Tier Separation:**
    - `Ranking Admins`: View all `/api/scoring/*` read/audit/dashboard/leaderboard endpoints + enter/correct quality inputs; `404` on formula writes & run create/publish.
    - `Ranking Config Admins`: View/create/activate `FormulaVersion` + **exclusive** write authority on `Season.scoring_cutoff_at`; `404` on scores, runs, audit, quality inputs.
    - `Ranking Publish Admins`: View run metadata, start `CalculationRun` (with read-only minimal formula ID/name list endpoint so UI dropdown works!), and publish runs; **`404` on `/runs/{id}/rankings/` member leaderboards** (and UI hides member links unless caller also holds `Ranking Admins`).
  - **Harmonization with Group 4 (Team Lead & Team Manager):** Global FCSS Ranking Governance roles oversee club-wide scoring infrastructure & confidentiality, while **Team Lead** and **Assigned Team Manager** (Group 4A/4B) hold strictly **team-scoped** Ranking visibility/assessment/publication for their own `TECHNICAL_TEAM` — and **Other Team Board Members (4C)** remain under **100% hard `404` stealth**.
