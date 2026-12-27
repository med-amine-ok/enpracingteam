# User Group 3: Technical Department Heads

> **Scope:** Strictly their headed Technical Department (`TECHNICAL_DEPARTMENT`, `is_team_board=False`) inside its owning `TECHNICAL_TEAM` (e.g., Formula Student `Aerodynamics`, `Chassis & Ergonomics`, `Electronics`, `Powertrain`, `Suspension & Steering`, or MATE ROV technical departments) — **strictly isolated from sibling technical departments, other technical teams, and Club departments**.
> **Reference Implementation:** [members/permissions.py](file:///c:/Users/pc/enpracingteam/backend/apps/members/permissions.py#L51-L56), [subsystems/permissions.py](file:///c:/Users/pc/enpracingteam/backend/apps/subsystems/permissions.py), [bom/permissions.py](file:///c:/Users/pc/enpracingteam/backend/apps/bom/permissions.py#L107-L125).

---

## 1. Identity & Membership Definition

### Current State (Code-Verified)
- Active `Membership` (`end_date__isnull=True`) with `role.role_type == MemberRoleType.HEAD_OF_DEPARTMENT` and `role.scope == RoleScope.TECHNICAL` on a `TECHNICAL_DEPARTMENT` (`is_team_board=False`).
- Synced by `GroupSyncService` into Django `Department Heads` group with **`is_staff = True`**, AND receives auto-synced `executive-bureau-member` membership.
- Minor inconsistency in current code: `IsDepartmentHeadTechnical` (`members/permissions.py:51-56`) checks only `role.scope == TECHNICAL`, while `MeSerializer.get_capabilities` (`members/serializers.py:642-650`) additionally checks `org_unit.type == TECHNICAL_DEPARTMENT`.

### Identified Problems Affecting Technical Department Heads Today
1. **CRITICAL — Cross-Team Escape via `WorkOrder.join_project()` (`task_management/services/work_orders.py:53-71`):** An FS Technical Dept Head (e.g. Powertrain Lead) can create a Work Order targeting a **MATE ROV** project with `subsystem=None`, auto-inserting `ProjectDepartment(project=ROV, org_unit=fs-powertrain)` and immediately gaining edit/delete access to MATE ROV's unassigned BOM assemblies/lines AND task creation in MATE ROV!
2. **CRITICAL — Unscoped `/api/finance/plan/*` Writes (`finance/permissions.py:23-59`):** Any FS Technical Dept Head can edit contingency rates and **delete MATE ROV** 2027 procurement budget items (and vice versa).
3. **CRITICAL — Auto-Synced `executive-bureau-member` Leaks:** Same club-wide leaks as Group 2 — reads ALL club/ROV budgets & sponsorships (`finance/access.py:58`), reads/downloads ALL Board/ROV restricted documents (`documents/access.py:27,33`), edits/cancels ALL meetings & Disciplinary Councils club-wide (`meetings/access.py:49-56`), and views/overwrites monthly ranking assessments of ALL club leaders (`ranking/access.py:36-41`).
4. **CRITICAL — Unscoped `/admin/subsystems/` via `is_staff = True` (`subsystems/admin.py`):** Any FS Technical Dept Head can open Django Admin and create/edit/delete **MATE ROV** or sibling FS departments' subsystems, tick any validation step, and alter any member-subsystem assignment!
5. **HIGH — BOM Cross-Department Reassignment & Unassigned Item Tampering (`bom/api/views.py:679-725, 832-867`, `bom/permissions.py:121-123`):**
   - A Tech Dept Head can `PATCH` an assembly/line they own and reassign its `owner_org_unit_id` to a sibling department (or clear it to `None`), because `PATCH` never re-checks permissions on the *new* owner.
   - Any participating Tech Dept Head can edit or delete **unassigned (`owner_org_unit=None`)** BOM assemblies/lines belonging to another section of the project.
   - **Frontend mismatch (`bom-workspace-page.tsx:508, 639, 831`):** UI displays Edit/Delete buttons on *every* department's assemblies when `can_edit_dept=true`, causing `403` errors when clicked on sibling departments.
6. **HIGH — Unilateral Cross-Team/Cross-Department Dependency Blocking (`task_management/views.py:888-914`):** `heads_any(prereq_dept, dep_dept)` lets Powertrain Head unilaterally place a blocking dependency on Electronics (or MATE ROV) and force-release prerequisites without the dependent department's consent.
7. **HIGH — Ranking Membership Leak & Termination on `/api/members/<pk>/manage/` (`members/serializers.py:1029`, `members/access.py:263`):** Sees and can terminate a regular engineer's confidential `ranking-*` membership.
8. **HIGH — Project Creation Bypasses Technical Team Ownership Rule (`projects/serializers.py:389-396`):** `ProjectViewSet.create` bypasses `ProjectService.validate_org_unit_ownership`, allowing a Tech Dept Head to create a Technical project owned directly by their `technical_department` instead of a `technical_team`.
9. **MEDIUM — Self-Approval of Deadline Relief & Blocker Impact (`task_management/views.py:967, 1046`):** A Tech Dept Head assigned to a Deliverable can validate their own blocker impact and approve their own deadline relief.
10. **MEDIUM — `above_led_unit_ids` & `MemberAdding.projects()` Climb to Club Root (`projects/access.py:88-100`, `members/access.py:290-303`):** Allows Tech Dept Heads to add members to `dept-projet` / root club projects and create legacy tasks in root projects.

### Target Definition
- Active `Membership` (`end_date__isnull=True`, `org_unit.is_active=True`) with `role.role_type == HEAD_OF_DEPARTMENT`, `role.scope == TECHNICAL`, on an `OrgUnit` where `type == TECHNICAL_DEPARTMENT` and `is_team_board == False`.
- **Managed Scope (`tech_headed_unit_ids`):** Strictly the headed `TECHNICAL_DEPARTMENT`(s) ONLY. Read-only upward awareness of their owning `TECHNICAL_TEAM` and Programs/Parts their department participates in — **zero write authority on sibling departments, parent `TECHNICAL_TEAM`, rival technical teams, or Club departments**.
- **`is_staff = False`:** No Django Admin `/admin/` or `/api/schema/` access.

---

## 2. Responsibilities

- Lead engineering execution within their Technical Department (e.g., Powertrain, Aerodynamics, Chassis & Ergonomics, Electronics, Suspension & Steering).
- Manage their department's non-leadership engineers (Main & Junior members) and assign/transition/unassign engineers to Subsystems belonging to their department.
- Create, edit, configure lifecycle steps for, and **validate lifecycle validation gates** on Subsystems owned by their department.
- Author and maintain their department's **BOM Assemblies, Lines, and P/M/F/T Cost Items** on draft BOMs for projects their department participates in.
- Create, assign, review, and validate **Work Orders, Deliverables, Legacy Tasks, Milestones, Blockers, and Relief** strictly within their department.
- Submit Step-1 approvals on Purchase Requests originating from their department or its subsystems.
- Monitor their department's budget (read-only), technical team procurement plan (scoped to their department/team), department documents/lessons, engagement (goals/trainings/volunteering), department meetings, and disciplinary reporting/warnings for their engineers.

---

## 3. Permissions by Module (Current vs. Target)

| Module | Current Behavior | Target Permissions | Scope | Key Restrictions & Safeguards |
|---|---|---|---|---|
| **Members & Directory** | View directory; contacts for direct headed dept; Add/Edit/End non-leadership members in headed dept (**BUG:** sees & can end ranking memberships; `projects()` climbs to root). | **View** directory (contacts for own dept members); **Create** (add) & **Edit** non-leadership members (`Main`/`Junior`) strictly inside `tech_headed_unit_ids` and participating own-team projects. | **Department** (`tech_headed_unit_ids`) | Cannot assign/end leadership, Team Board, or Ranking roles; cannot edit email or any leader; cannot add members to Club root or rival team projects. |
| **Org Units & Roles** | View all; no API writes. | **View** only (Org Chart & non-ranking Roles). | **Read-only Global** | Cannot create/edit OrgUnits or Roles; cannot access `/api/permission-groups/`. |
| **Projects** | View all; Create via legacy endpoint (**bypasses ownership rule!**); Edit only projects owned directly by own tech dept; no Delete, no Team management, no Wizard. | **View** all; **NO Project creation or deletion** (Technical Programs & Parts belong to `TECHNICAL_TEAM` and are created/managed by System Admins & owning Team Board!). Participate in own-team projects where dept is linked. | **Read-only / Department Participant** | Cannot create Technical Programs/Parts, cannot change project status/PM/roster, cannot use Wizard. |
| **Subsystems** | Full CRUD, Lifecycle config, Validation step ticks, Engineer assign/transition/unassign strictly on own `technical_department` (**BUG:** unscoped `/admin/subsystems/` + frontend create dropdown lists all depts). | **View** all; **Create, Edit (metadata/status/lifecycle), Delete (if unreferenced), Approve (validate steps), Manage (assign/transition/unassign engineers)** strictly on subsystems where `subsystem.org_unit_id in tech_headed_unit_ids`. | **Department** | Cannot move `subsystem.org_unit` out of own dept; cannot Clone Blueprint across projects (Team Board / System Admin only); cannot edit global lifecycle catalog. |
| **BOM** | View/Export all; Edit assemblies/lines/cost items for own dept (**BUG:** also edits `owner_org_unit=None` and can reassign ownership on PATCH; UI shows buttons on sibling depts!). | **View, Export** own-team BOMs; on **draft** BOMs of own-team projects where dept participates: **Create, Edit, Delete** Assemblies, Lines & Cost Items owned strictly by `tech_headed_unit_ids`. | **Department** (Draft BOMs only) | Cannot create/delete BOMs, manage sections, submit/approve BOMs, generate PRs, edit Rate Catalog, reassign items to other depts, or mutate `owner_org_unit=None` assemblies. |
| **Tasks (Legacy) & Work (`task_management`)** | Head/Validator on own dept (**BUG:** `executive-bureau`, `join_project()` into ROV, unilateral cross-dept dependency block/release, self-approved relief/blocker impact). | **View** official work; **Create, Edit, Approve (validate/review/proposals/blockers/relief)** strictly for WOs, Deliverables & Tasks owned by `tech_headed_unit_ids` inside own-team projects. | **Department** | Cannot attach own dept to foreign projects via `join_project()`; cannot unilaterally block/manual-release foreign depts; **SoD:** cannot review own submission or approve own relief/blocker impact; cannot mutate active WO budgets/weights/dates (Superuser only). |
| **Ranking & FCSS Scoring** | Legacy `/api/ranking/*`: own dept + **all leaders via `executive-bureau` bug**! FCSS: `200` on `/quality-inputs/` for `led_unit_ids`; `/api/auth/me/` emits `capabilities.ranking`. | **Operational Quality Input:** May enter deliverable quality evaluation strictly for `tech_headed_unit_ids` deliverables (isolated from scoring formulas/runs/leaderboards). **Monthly Ranking:** Own dept engineers ONLY (never self, never sibling depts, never `executive-bureau`, never publish). | **Department** (Own dept engineers only, never self) | Zero access (`404`) to `/api/scoring/scores/*`, `/runs/*`, `/formulas/*`, `/audit/*`, `/dashboard/*`, or other departments' quality inputs. |
| **Reporting** | Dashboard (`200`) scoped to own dept; Weekly/Monthly reports `403`. | **View** operational Dashboard strictly scoped to `tech_headed_unit_ids`. | **Department** | No team-wide or club-wide executive reports (`403`). |
| **Discipline** | Report/Issue warnings for own dept members (cross-unit leak on multi-unit members!); cannot cancel warnings or manage exclusions. | **View** own dept incidents; **Create** reports & warnings + record council for own dept members. | **Department** | Cannot see other depts'/teams' reports on shared members; cannot cancel warnings or touch exclusions. |
| **Engagement** | Follow own dept engineers (sheets, goals, trainings, volunteering). | **View, Create, Edit, Approve** goals, trainings, volunteering strictly for own dept engineers. | **Department** | Volunteering validation applies only to own dept members; no `/charter-issues/`. |
| **Meetings** | **BUG:** `is_bureau=True` grants club-wide CRUD on ALL meetings, Councils & private excuses! | **View** invited/organised + own dept meetings; **Create, Edit, Run** meetings strictly for `tech_headed_unit_ids`; view own dept presence. | **Department** | No access to other depts'/teams' meetings, Disciplinary Councils, private excuse notes, or excuse decisions. |
| **Documents & Knowledge Base** | **BUG:** `is_bureau=True` grants club-wide read/download of ALL restricted docs & edit of ALL lessons! | **View** whole-team + own team + own dept/project docs; **Create, Edit** docs & lessons strictly in `tech_headed_unit_ids` & own subsystems; **Delete** own uploads only. | **Department** | Cannot read Board/Finance/rival-team restricted docs; cannot upload into foreign folders. |
| **Purchasing** | View all PRs; supplier contacts visible; Step 1 approve own dept & its subsystems (**+ `executive-bureau` bug**). | **View** own dept/team PRs; **Create** PRs for own dept/subsystems; **Approve (Step 1)** PRs for `tech_headed_unit_ids` (never self-approve final step). | **Department** | No Step-2 approval, ordering, receiving, supplier writes, or shipping addresses. |
| **Inventory & Equipment** | View all; own reservations/loans; no management writes. | **View** catalog; **Create** own reservations/loans (if certified). | **Self / Read-only** | No warehouse stock adjustments, equipment CRUD, loan approvals, or safety certifications. |
| **Finance (Accounting + Budget Plan)** | **BUG:** `is_bureau=True` leaks ALL club/ROV budgets & sponsors; `/api/finance/plan/*` allows editing/deleting **MATE ROV** & Club budget items! | **View (Read-only)** ONLY own dept's fiscal budget/expenses + own technical team's Budget Plan blocks. **Optional scoped edit** ONLY on `BudgetItem` rows belonging to own department/block (never modifying block contingency rates or other teams' blocks!). | **Department** | Strictly blocked from editing or viewing rival team (`fs_ic_ev` vs `mate_rov`) budget blocks, club budgets, expenses, or sponsorships. |
| **Communication & Assistant** | Own notifications (**BUG:** gets all leaders' discipline/ranking alerts via `executive-bureau`!); Assistant chat. | Own & own-dept operational notifications; Assistant chat scoped to `public` + own-team + own-dept sources. | **Department / Self** | No Assistant source management (`403`). |
| **Administration** | Currently `is_staff=True` -> `/admin/` & `/api/docs/`! | **Denied (`403`/`404`).** | **None** | `is_staff=False`. |

---

## 4. Explicit Restrictions & Dependencies

- **Strict Horizontal & Vertical Isolation:** Cannot modify sibling technical departments (e.g., Powertrain Head cannot touch Electronics subsystems, BOM assemblies, or WOs), cannot modify the parent `TECHNICAL_TEAM` or Team Board, and cannot touch rival technical teams (FS <-> MATE ROV) or Club departments.
- **No Project / OrgUnit Structural Authority:** Creating/editing Technical Programs/Parts, cloning blueprints across projects, moving subsystems between departments, designating Project Managers, or editing technical `OrgUnit`s belongs exclusively to the owning **Team Board** (Group 4) and **System Administrators** (Group 1).
- **Dependencies:** Requires unifying `IsDepartmentHeadTechnical` to verify `org_unit.type == TECHNICAL_DEPARTMENT` and `is_team_board == False`, fixing BOM PATCH ownership validation, blocking `WorkOrder.join_project()` cross-team injection, scoping `/api/finance/plan/*` by team/dept, excluding `executive-bureau-member`, and setting `is_staff=False`.

---

## 5. Frontend Visibility

- **Sidebar Navigation:** Sees Home, Profile, Notifications, Directory (Add/Edit buttons scoped to own dept), Org Chart (read-only), **Team Dashboard (`/team` — own dept only, NO `/team/reports`)**, Engagement (+ `/engagement/team`), Discipline (+ `/discipline/report`, `/discipline/new`), Projects (read-only; **NO New Project / NO Wizard**), Subsystems (+ Create/Edit/Lifecycle/Assign buttons filtered strictly to own dept), BOM (Edit/Add buttons shown **ONLY** on assemblies/lines owned by own dept in draft BOMs; **NO Rate Catalog / NO Submit-Approve**), Tasks, Work (Head actions strictly on own dept), Meetings (+ `/meetings/new` scoped to own dept), Documents & Lessons, Assistant (chat only), Workshop (member view), Purchasing (Step-1 approve own dept), Stock (read-only), Finance (own dept budget read-only + own dept budget plan items).
- **Hidden Modules:** `/admin/roles`, `/projects/wizard`, `/projects/new`, `/scoring/*`, `/team/reports`, `/meetings/excuses`, `/assistant/sources`, `/workshop/loans`, `/workshop/new`, `/stock/new`, `/finance/expenses/new`, `/finance/sponsors`, `/admin/`, `/api/docs/`.
