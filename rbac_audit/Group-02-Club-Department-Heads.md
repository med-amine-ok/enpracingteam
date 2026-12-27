# User Group 2: Club Department Heads

> **Scope:** Their headed Club Department (`CLUB_DEPARTMENT`) and any direct child Club Poles (`CLUB_POLE`) — **strictly excluding `TECHNICAL_TEAM` subtrees** (Formula Student, MATE ROV, etc.) and excluding `executive-bureau`.
> **Examples in Seeded Club:** Heads of Business & Innovation (`dept-business-projects`), Information Systems (`dept-information-systems` — *note: IS Lead also carries `SYSTEM_ADMIN` capability*), Media & Scientific Journalism (`dept-media`), Operations & Partnerships (`dept-operations` — *also carries Operations/Logistics capabilities*), Training & Industry (`dept-training-industry`), and Club Project Department (`dept-projet`).
> **Reference Implementation:** [members/permissions.py](file:///c:/Users/pc/enpracingteam/backend/apps/members/permissions.py#L43-L48), [members/access.py](file:///c:/Users/pc/enpracingteam/backend/apps/members/access.py#L177-L303).

---

## 1. Identity & Membership Definition

### Current State (Code-Verified)
- Active `Membership` (`end_date__isnull=True`) with `role.role_type == MemberRoleType.HEAD_OF_DEPARTMENT` and `role.scope == RoleScope.CLUB` (typically on `org_unit.type in (CLUB_DEPARTMENT, CLUB_POLE)`).
- Synced by `GroupSyncService` into Django `Department Heads` group with **`is_staff = True`** (`group_sync_service.py:124, 416`), AND automatically receives an `executive-bureau-member` membership in `org_unit="executive-bureau"` via `sync_executive_bureau()`.

### Identified Problems Affecting Club Department Heads Today
1. **CRITICAL — `dept-projet` Head Over-Reaches Into All Technical Teams (`seed_org_units.py:53-61`, `projects/access.py:60-71`):** Because `fs-team` and `rov-team` are children of `dept-projet`, `dept-projet.descendant_ids()` includes every Formula Student and MATE ROV department. Consequently, the Club Project Department Head currently gets full edit/validate/review/budget/quality powers over **both Formula Student AND MATE ROV**, breaking autonomous Technical Team isolation!
2. **CRITICAL — Auto-Synced `executive-bureau-member` Causes Massive Cross-Club Leaks:**
   - Sees ALL club/FS/ROV budgets, un-imputed expenses, and sponsorships (`finance/access.py:58`).
   - Sees and downloads ALL restricted/Board/FS/ROV documents & edits all lessons (`documents/access.py:27,33-34`).
   - Sees, edits, cancels, and runs ALL meetings club-wide — including **Disciplinary Councils** and private medical/family excuse notes (`meetings/access.py:49-56`).
   - Sees & can **overwrite monthly ranking assessments** of EVERY other leader in the club (including President & Board!) (`ranking/access.py:36-41`).
   - Receives confidential disciplinary warning & contribution alerts for every leader in the club (`communication/notify.py:549-564`).
3. **CRITICAL — Unscoped `/admin/` & `/api/schema/` via `is_staff = True`:**
   - Every Club Dept Head can open `/admin/subsystems/` and **create/edit/delete ANY Formula Student or MATE ROV subsystem** (`subsystems/admin.py` has no scoping!).
   - Can open `/admin/members/member/` and set `is_active=False` on a Board Member in their department (`members/admin.py:75,90`).
   - Can open `/admin/members/role/` and `/api/docs/` to view all confidential Ranking roles and `/api/scoring/*` endpoints.
4. **CRITICAL — Unscoped `/api/finance/plan/*` Writes (`finance/permissions.py:23-59`):** Any Club Dept Head (e.g. Media Head) can edit contingency rates and **delete Formula Student or MATE ROV 2027 procurement budget items**!
5. **HIGH — Ranking Membership Leak & Termination via `/api/members/<pk>/manage/` (`members/serializers.py:1029`, `members/access.py:263`):** A Club Dept Head managing a regular member in their department sees the member's confidential `ranking-*` memberships and can **terminate** them (`can_end` only checks `not is_leadership`).
6. **HIGH — `WorkOrder.join_project()` Cross-Team Injection (`task_management/services/work_orders.py:53-71`):** Any Club Dept Head can file a Work Order against MATE ROV or FS, injecting their club department into `ProjectDepartment` and gaining BOM edit access on unassigned assemblies.
7. **MEDIUM — `MemberAdding.projects()` & `above_led_unit_ids` Climb to Club Root (`members/access.py:290-303`, `projects/access.py:88-100`):** Gives every Club Dept Head access to add members and create tasks on root-level projects.

### Target Definition
- Active `Membership` (`end_date__isnull=True`, `org_unit.is_active=True`) with `role.role_type == HEAD_OF_DEPARTMENT` and `role.scope == CLUB` on a `CLUB_DEPARTMENT` or `CLUB_POLE`.
- **Managed Subtree (`club_headed_unit_ids`):** The headed `CLUB_DEPARTMENT`/`CLUB_POLE` plus descendant `CLUB_POLE` units ONLY — **traversal STOPS at `TECHNICAL_TEAM` boundaries** (`fs-team`, `rov-team`, etc. are excluded from `dept-projet` Head's operational write scope).
- **`is_staff = False`:** No Django Admin `/admin/` or `/api/schema/` access (unless also a System Administrator like `information-systems-lead`).
- `executive-bureau-member` membership is purely informational and grants **zero** elevated privileges.

---

## 2. Responsibilities

- Recruit, onboard, edit (non-leadership identity/status), and manage non-leadership member assignments within their Club Department and child Poles.
- Create and manage **Club Projects** (`project_type=club`) owned by their department (with optional `related_technical_project` linkage).
- Plan, assign, review, and validate Work Orders, Deliverables, Legacy Tasks, and Milestones owned by their Club Department.
- Approve Step-1 Purchase Requests originating from their Club Department (or Club Projects).
- Monitor their Club Department's own fiscal budget and expenses (read-only) and collaborate on their department's documents and lessons learned.
- Track engagement (goals, training plans, volunteering validation), report/issue disciplinary warnings for their own department members, and view their department's operational health dashboard.

---

## 3. Permissions by Module (Current vs. Target)

| Module | Current Behavior | Target Permissions | Scope | Key Restrictions & Safeguards |
|---|---|---|---|---|
| **Members & Directory** | View all active members; contacts for direct headed units only; Add non-leadership members to headed units + descendants; Edit/end non-leadership memberships (**BUG:** sees & can end ranking memberships; `projects()` climbs to root). | **View** directory (contacts for headed Club Dept + child Poles); **Create** (add) & **Edit** non-leadership members & non-leadership memberships strictly in `club_headed_unit_ids`. | **Department** (`club_headed_unit_ids`) | Cannot assign/end leadership or ranking roles; cannot edit email or any leader/System Admin; cannot delete members; ranking memberships completely stripped from `/manage/`. |
| **Org Units & Roles** | View all; cannot create/edit OrgUnits or Roles (except raw `/admin/` leaks). | **View** only (Org Chart & non-ranking Roles). | **Read-only Global** | Cannot create/edit/delete OrgUnits or Roles; cannot access `/api/permission-groups/`. |
| **Projects** | View all; Create Club projects for own unit (no PM picker, no Wizard); Edit own dept projects (`dept-projet` Head leaks into FS/ROV!). | **View** all; **Create** & **Edit** Club projects owned by `club_headed_unit_ids` (no PM reassignment unless System Admin; no Wizard; no Delete). | **Department** (Club Projects only) | `dept-projet` Head CANNOT edit FS/ROV Technical Programs or Parts. Cannot delete projects or manage Technical Team rosters. |
| **Subsystems & BOM** | API: View all (no write, except `dept-projet` Head via legacy step PATCH, or Club Head via `WorkOrder.join_project()` BOM exploit!). `/admin/`: full CRUD bug! | **View** read-only (non-sensitive summary); **NO Create/Edit/Delete/Validate/Manage** on Subsystems or Technical BOMs (unless Club dept explicitly participates as a `ProjectDepartment` on a Club Project). | **Read-only** | Remove `/admin/subsystems/` access; block Club units from joining Technical BOMs/Subsystems without Technical Team authorization. |
| **Tasks (Legacy) & Work (`task_management`)** | Head powers on `led_unit_ids` (leaks `executive-bureau`, `dept-projet` -> FS/ROV, `join_project()` -> ROV, unilateral cross-dept dependencies). | **View** official club work; **Create, Edit, Approve (validate/review/proposals/blockers/relief)** strictly for WOs, Deliverables & Tasks owned by `club_headed_unit_ids`. | **Department** | Cannot inject WOs into foreign projects; cannot unilaterally block/release foreign team deliverables; cannot validate own work or self-approve relief; cannot modify seasons. |
| **Ranking & FCSS Scoring** | Legacy `/api/ranking/*`: sees & assesses own dept + **all leaders via `executive-bureau` bug**! FCSS: `200` on `/quality-inputs/` for `led_unit_ids`; `/api/auth/me/` emits `capabilities.ranking`. | **Quality Inputs (Operational Review):** May submit department deliverable quality evaluations strictly for `club_headed_unit_ids` (if Policy D-3 department quality input is retained), with zero access to FCSS formulas, runs, leaderboards, or other departments. **Monthly Ranking:** Own dept members ONLY (never `executive-bureau` leaders, never self, never publish). | **Department** (Strictly own dept members, never self) | Zero access (`404`) to `/api/scoring/scores/*`, `/runs/*`, `/formulas/*`, `/audit/*`, `/dashboard/*`, or other departments' quality inputs. |
| **Reporting** | Dashboard (`200`) scoped to own dept (`dept-projet` rolls up FS/ROV); Weekly/Monthly reports `403`. | **View** operational health Dashboard strictly scoped to `club_headed_unit_ids` (excluding `TECHNICAL_TEAM` subtrees). | **Department** | No club-wide Weekly/Monthly executive reports or PDF/XLSX exports (`403`). |
| **Discipline** | Report/Issue warnings for own dept members (cross-unit leak if member is in 2 depts!); cannot cancel warnings or manage exclusions. | **View** reports/warnings scoped to own dept incidents; **Create** reports & warnings + record council for own dept members. | **Department** | Cannot see confidential reports filed by other departments/teams about a shared member; cannot cancel warnings or propose/confirm/abandon exclusions. |
| **Engagement** | Follow own dept members: view sheets, set/assess goals, plan/follow trainings, validate volunteering (**BUG:** cross-dept participant validation). | **View, Create, Edit, Approve** goals, trainings, and volunteering strictly for `club_headed_unit_ids` members. | **Department** | Volunteering validation covers only members in `club_headed_unit_ids` (or requires co-validation per dept). No club-wide `/charter-issues/`. |
| **Meetings** | **BUG:** `is_bureau=True` gives club-wide CRUD on ALL meetings & Disciplinary Councils & private excuses! | **View** invited/organised + own dept meetings; **Create, Edit, Run** meetings strictly scoped to `club_headed_unit_ids`; view own dept presence. | **Department** | Cannot view/edit/cancel other depts'/teams' meetings or Disciplinary Councils; cannot view private `excuse_reason`/`excuse_note` of non-managed meetings; cannot decide club-wide excuses. |
| **Documents & Knowledge Base** | **BUG:** `is_bureau=True` gives club-wide read/download of ALL Board/FS/ROV docs & edit of ALL lessons! | **View, Create, Edit** documents & lessons strictly in whole-team public folders + `club_headed_unit_ids` + own Club Projects; **Delete** own uploads only. | **Department** | Cannot read/download Board, Finance, or Technical Team restricted docs; cannot upload into foreign folders. |
| **Purchasing** | View all PRs; supplier contacts visible; Step 1 approve own unit (**+ `executive-bureau` bug**); cannot Step 2 approve, order, or see shipping addresses *(unless Operations Lead)*. | **View** own dept PRs (and summary); **Create** PRs for own dept; **Approve (Step 1)** PRs for `club_headed_unit_ids` (never self-approve final step). | **Department** | No Step-2 approval, ordering, receiving, supplier writes, or shipping addresses (those belong strictly to `procurement.*` capability — see Group 6). |
| **Inventory & Equipment** | View all; own reservations/loans; no management writes *(unless Operations Lead)*. | **View** catalog; **Create** own reservations/loans (if certified). | **Self / Read-only** | No stock adjustments, equipment CRUD, loan approvals, or certifications (unless holding `inventory.manage` / `equipment.*` capability). |
| **Finance (Accounting + Budget Plan)** | **BUG:** `is_bureau=True` exposes ALL club budgets/expenses/sponsors, AND `/api/finance/plan/*` allows editing/deleting FS & ROV 2027 budget items! | **View (Read-only)** ONLY budgets & expenses belonging to `club_headed_unit_ids`. **NO access** to Technical Budget Plans (`fs_ic_ev`, `mate_rov`) or Sponsorships *(unless Operations/Finance capability)*. | **Department (Read-only)** | Strictly blocked from editing `/api/finance/plan/*` blocks/items belonging to Technical Teams and from reading other depts'/Board budgets & sponsors. |
| **Communication & Assistant** | Own notifications (**BUG:** gets all leaders' discipline/ranking alerts via `executive-bureau`!); Assistant chat (no sources). | Own & own-dept operational notifications only; Assistant chat scoped to `public` + `club` + own-dept sources. | **Department / Self** | No Assistant source management (`403`). |
| **Administration** | Currently has `is_staff=True` -> `/admin/` & `/api/docs/`! | **Denied (`403`/`404`).** | **None** | `is_staff=False` unless also a System Administrator. |

---

## 4. Explicit Restrictions & Dependencies

- **Never elevates to Technical Team or System Admin:** Even `dept-projet` Head cannot alter Formula Student or MATE ROV projects, teams, subsystems, BOMs, or work orders unless explicitly given a role inside that technical team.
- **No leadership escalation:** Cannot create/assign/end `is_leadership=True` roles, `ADMIN`/`HEAD_OF_DEPARTMENT` roles, Club Board/Bureau positions, or confidential Ranking roles.
- **Orthogonal Capabilities (Additive):** Specific Club Dept Heads hold additional explicitly granted capabilities via Group 6:
  - `Information Systems Lead` -> also holds `RoleCapability.SYSTEM_ADMIN` (Group 1).
  - `Operations & Partnerships Lead` -> also holds `procurement.approve_operations`, `procurement.fulfill`, `sponsorship.manage`, `inventory.manage`, `equipment.manage` (Group 6).
- **Dependencies:** Requires stopping `descendant_ids()` traversal at `TECHNICAL_TEAM` for Club-scoped heads (`club_headed_unit_ids`), excluding `executive-bureau-member` from every access helper, and setting `is_staff=False` for `Department Heads`.

---

## 5. Frontend Visibility

- **Sidebar Navigation:** Sees Home, Profile, Notifications, Directory, Org Chart, **Team Dashboard (`/team` — scoped to own dept, NO `/team/reports` tab)**, Engagement (+ `/engagement/team`), Discipline (+ `/discipline/report`, `/discipline/new`), Projects (+ `/projects/new` for Club projects only; **NO Wizard**), Subsystems (read-only), BOM (read-only), Tasks, Work, Meetings (+ `/meetings/new` scoped to own dept; **NO `/meetings/excuses`**), Documents & Lessons, Assistant (chat only; **NO `/assistant/sources`**), Workshop (member view; **NO `/workshop/loans` or `/workshop/new`** unless Operations), Purchasing (own dept approvals; **NO ordering/suppliers write** unless Operations), Stock (read-only; **NO `/stock/new`** unless Operations), Finance (own dept budget read-only; **NO `/finance/expenses/new`**, **NO `/finance/sponsors`** unless Operations, **NO `/finance/plan` write**).
- **Hidden Modules:** `/admin/roles`, `/projects/wizard`, `/scoring/*`, `/team/reports`, `/meetings/excuses`, `/assistant/sources`, `/admin/`, `/api/docs/`.
- **Editable vs. Read-Only Controls:** Editable strictly for own department's non-leadership members, Club projects, WOs/Deliverables/Tasks, Step-1 PR approvals, dept meetings, dept docs, goals/trainings/volunteering, and dept warnings. Read-only on Subsystems, BOMs, Stock, Workshop, and own dept Budgets.
