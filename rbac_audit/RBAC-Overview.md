# ENP Racing Team ERP — Global RBAC & Permissions Architecture Overview

> **Audit Scope & Status:** Read-only full-codebase audit of all **20 Django backend apps**, Django Admin/OpenAPI/Auth infrastructure, and **25 Next.js frontend feature modules** (`90+` authenticated routes). **No source code, database schema, or seed data has been modified.**
>
> **Companion Documents in `rbac_audit/`:**
> - [Group-01-System-Administrators.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Group-01-System-Administrators.md)
> - [Group-02-Club-Department-Heads.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Group-02-Club-Department-Heads.md)
> - [Group-03-Technical-Department-Heads.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Group-03-Technical-Department-Heads.md)
> - [Group-04-Team-Board-Members.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Group-04-Team-Board-Members.md)
> - [Group-05-Regular-Members.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Group-05-Regular-Members.md)
> - [Group-06-Specialized-Operational-Roles.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Group-06-Specialized-Operational-Roles.md)
> - [Permission-Matrix.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Permission-Matrix.md)
> - [Module-Visibility-Matrix.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Module-Visibility-Matrix.md)
> - [Security-Audit.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Security-Audit.md)
> - [RBAC-Implementation-Plan.md](file:///c:/Users/pc/enpracingteam/rbac_audit/RBAC-Implementation-Plan.md)

---

## 1. Discovered ERP Footprint (Actual Codebase Inventory)

Static inspection of `backend/config/settings.py:55-84`, `backend/config/urls.py:21-49`, and `frontend/src/features/` confirms **20 backend Django applications** (including **6 modules beyond standard ERP summaries**: `bom`, `task_management`, `discipline`, `engagement`, `meetings`, `assistant`, plus scaffolded `telemetry`) and **25 frontend feature modules**:

| # | Backend App | URL Mount (`config/urls.py`) | Current Access Engine(s) | Frontend Feature(s) | Status |
|---|---|---|---|---|---|
| 1 | `apps.members` | `/api/auth/*`, `/api/members/*`, `/api/org-units/*`, `/api/roles/*`, `/api/memberships/*`, `/api/permission-groups/*`, `/api/executive-bureau/` | `members/access.py`, `members/permissions.py`, `group_sync_service.py` | `auth`, `directory`, `members`, `org-chart`, `profile` | Production |
| 2 | `apps.projects` | `/api/projects/*`, `/api/projects/wizard/*` | `projects/access.py` (`WorkAccess`), `projects/permissions.py` | `projects` | Production |
| 3 | `apps.subsystems` | `/api/subsystems/*`, `/api/lifecycle-steps/` | `subsystems/permissions.py` + `projects/access.py` (legacy PATCH) | `subsystems` | Production |
| 4 | `apps.bom` | `/api/bom/*` | `bom/permissions.py` | `bom` | Production |
| 5 | `apps.tasks` | `/api/tasks/*` | `tasks/permissions.py` -> `projects/access.py` (`WorkAccess`) | `tasks`, `work`, `home` | Production (Legacy Tasks) |
| 6 | `apps.task_management` (Work) | `/api/work/*` | `task_management/access.py` (`Access`) | `workflow` | Production (Work Orders & Deliverables) |
| 7 | `apps.task_management` (Scoring) | `/api/scoring/*` (`urls_scoring.py`) | `task_management/scoring_views.py` (`404` stealth) | `scoring`, `workflow/hub/ranking-data-page.tsx` | Production (FCSS Confidential Scoring) |
| 8 | `apps.ranking` | `/api/ranking/*`, `/api/contributions/*` | `ranking/access.py` (`RankingAccess`, `403` denial) | `ranking` | Production (Monthly Ranking) |
| 9 | `apps.reporting` | `/api/reporting/*` | `reporting/access.py` (`ReportingAccess`) | `team` | Production |
| 10 | `apps.discipline` | `/api/discipline/*` | `discipline/access.py` (`DisciplineAccess`) | `discipline` | Production |
| 11 | `apps.engagement` | `/api/engagement/*`, `/api/objectives/*`, `/api/trainings/*`, `/api/volunteering/*` | `engagement/access.py` (`EngagementAccess`) | `engagement` | Production |
| 12 | `apps.meetings` | `/api/meetings/*` | `meetings/access.py` (`MeetingAccess`) | `meetings` | Production |
| 13 | `apps.documents` | `/api/documents/*`, `/api/lessons/*` | `documents/access.py` (`DocumentAccess`) | `documents` | Production (Documents & Knowledge Base) |
| 14 | `apps.purchasing` | `/api/purchasing/*` | `purchasing/access.py` (`PurchasingAccess`) | `purchasing` | Production |
| 15 | `apps.inventory` | `/api/inventory/*` | `inventory/access.py` (`StockAccess`) | `stock` | Production |
| 16 | `apps.equipment` | `/api/equipment/*`, `/api/equipment-reservations/*`, `/api/equipment-loans/*` | `equipment/access.py` (`EquipmentAccess`) | `workshop` | Production |
| 17 | `apps.finance` (Accounting + Plan) | `/api/finance/*` & `/api/finance/plan/*` | **Dual engines:** `finance/access.py` (`FinanceAccess`) + `finance/permissions.py` (`IsFinancePlanEditorOrReadOnly`) | `finance` | Production |
| 18 | `apps.communication` | `/api/notifications/*` | Scoped `Notification.objects.filter(member=user)` + `notify.py` / `emails.py` / `guards.py` | `notifications` | Production |
| 19 | `apps.assistant` | `/api/assistant/*` | `assistant/views.py` (`manages_sources`) + unscoped RAG `answering.py` | `assistant` | Production (Local Ollama RAG) |
| 20 | `apps.telemetry` | *(Not mounted in `config/urls.py`)* | Django Admin only (`telemetry/admin.py`) | None | Scaffolded (Models + Admin only) |
| — | **Administration & Meta** | `/admin/`, `/api/schema/`, `/api/docs/`, `/api/health/` | Django `is_staff` / `auth.Group`, DRF `IsAdminUser`, `AllowAny` | `/admin/roles` | Production |

---

## 2. Executive Assessment: Current State vs. Systemic Root Causes

The current codebase already has strong foundational models (`OrgUnit` tree with 6 canonical types, `Role` with `role_type`/`scope`/`permission_group`/`default_scope_level`, `Membership`, `ProjectMember`, 7 predefined Django `auth.Group`s synced via `GroupSyncService`, and HttpOnly JWT + double-submit CSRF). However, **authorization is fragmented across 14 separate per-app `access.py` / `permissions.py` files** that diverge on identity definitions, causing **7 systemic architectural failures** verified directly in code:

### Systemic Root Cause 1 — Auto-Synced `executive-bureau-member` Contaminates Leadership Checks
`sync_executive_bureau()` (`backend/apps/members/services/group_sync_service.py:513-556`) automatically assigns every member holding any `grants_executive_bureau=True` role (every Club Dept Head, Technical Dept Head, Team Board member, Board member, Treasurer) an active membership in `org_unit="executive-bureau"` with role `executive-bureau-member` (`role_type=ADMIN, is_leadership=True`).
- **4 access engines and 1 notification helper fail to exclude `executive-bureau-member`:**
  1. `FinanceAccess._memberships()` (`finance/access.py:58`) -> **every leader** gets `is_bureau=True` -> read access to ALL club budgets, expenses, and sponsorships.
  2. `MeetingAccess._memberships()` (`meetings/access.py:49-56`) -> **every leader** gets `is_bureau=True` -> full read/edit/cancel/run access to ALL meetings including confidential Disciplinary Councils and private medical/family excuse notes, PLUS full read/download of ALL restricted/Board/cross-team documents via `DocumentAccess` (`documents/access.py:27,33-34`)!
  3. `WorkAccess.led_unit_ids` (`projects/access.py:60-71`) & `task_management.Access.led_unit_ids` (`task_management/access.py:42-56`) -> **every leader** leads `executive-bureau` -> every leader can view/overwrite monthly ranking assessments of EVERY OTHER leader (including President & rival teams!) via `ranking/access.py:36-41`, access `/api/scoring/quality-inputs/`, and edit/approve `executive-bureau` PRs.
  4. `communication/notify.py:549-564` (`unit_leaders`) -> broadcasts confidential disciplinary warnings, contribution proposals, and budget alerts of any leader to **every leader in the club**.

### Systemic Root Cause 2 — Hardcoded `TEAM_MANAGER_ROLE = "team-manager"` Grants Global Club System Admin
`backend/apps/members/access.py:44-65` hardcodes `ADMIN_ROLES = ("team-manager", "information-systems-lead")` inside `governing()` and `GroupSyncService._grants_club_admins_group()` (`group_sync_service.py:242`).
- Seeded Formula Student `team-manager` (Imane Lounis, on `fs-team-board`) receives full global **Club System Administrator** privileges (`Admins` group, `is_staff=True`, `is_club_admin=True`) across Formula Student, MATE ROV, and every Club department (Finance, Discipline exclusions, Wizard, Role management, etc.).
- Meanwhile, newly created Programs via the Wizard create `p{id}-team-manager` (`code != "team-manager"`), which stays team-scoped! Reusing the catalog `"Team Manager"` role on any technical team silently escalates that user to System Administrator.

### Systemic Root Cause 3 — `fs-team-board` Sibling Placement Breaks Uniform Team Board Authority
In the org tree (`seed_org_units.py:53-60`), `fs-team-board` (`type=TECHNICAL_DEPARTMENT`) is a **leaf sibling** of `fs-powertrain`, `fs-chassis-ergonomics`, `fs-aerodynamics`, `fs-electronics`, `fs-suspension-steering` under `fs-team`.
- `is_technical_team_admin()` (`members/access.py:96-143`) climbs from `fs-team-board` up to `fs-team` -> properly grants full FS subtree authority in `subsystems`, `bom`, `org-units`, and `projects` team management.
- `WorkAccess` (`projects/access.py`), `task_management.Access` (`task_management/access.py`), `MemberAdding` (`members/access.py:233`), `ContactAccess` (`members/access.py:188`), `PurchasingAccess`, `DocumentAccess`, `DisciplineAccess`, `EngagementAccess`, and `ReportingAccess` only inspect `descendant_ids()` -> leaving non-PM Team Board members (`Chief Engineer`, `Manufacturing & Workshop Lead`, new Program `Team Manager`) **under-privileged on their own team's projects, tasks, work orders, members, and documents**, while simultaneously giving `dept-projet` Head (parent of BOTH `fs-team` and `rov-team`) **over-privileged cross-team write authority over both FS and MATE ROV**!

### Systemic Root Cause 4 — Fragmented Dual Ranking Systems & Severe Stealth Leakage to Unauthorized Team Board Members
Two parallel ranking/scoring systems exist (`apps.ranking` Monthly Ranking at `/api/ranking/*` + `apps.task_management` FCSS Scoring at `/api/scoring/*` and `/work/ranking-data`), with severe leakage to unauthorized Team Board members (e.g., Chief Engineer, Workshop Lead):
- Sidebar (`app-shell.tsx:104`), Home Dashboard (`home-dashboard.tsx:157`), Profile `EmailTopic.RANKING` (`email-preference.tsx:39`), `/ranking/*`, `/work/ranking-data`, `/members/[id]` (`member-sheet.tsx:290-308`), legacy Tasks `quality_mark`, and notifications expose Ranking openly to ALL Team Board members.
- Backend `task_management/access.py:42-56` grants `/api/scoring/quality-inputs/`, `scoring_cutoff_at`, `rights.enter_quality`, `budget_tier`, and `wo_budget_rubric` to Team Board members via `role__is_leadership=True`.
- `GroupSyncService` sets `is_staff=True` on `Department Heads` (which includes Team Board members!), exposing `/api/schema/` and `/api/docs/` (all `/api/scoring/*` routes) and unscoped Django Admin `/admin/` (ranking roles/memberships + unscoped `subsystems` CRUD).
- **CRITICAL Escalation:** `ProjectMemberWriteSerializer` (`projects/serializers.py:521`) allows any Project Manager or Team Board member to assign themselves `ranking-admin` / `ranking-config-admin` / `ranking-publish-admin` via `POST /api/projects/{id}/members/`, bypassing FCSS isolation completely!

### Systemic Root Cause 5 — `give_manager_role()` Auto-Promotes Technical Part PMs to Club `dept-projet` Head
When a Technical Team Admin names a PM on an FS Part (`projects/services/project_service.py:31-62`), `give_manager_role()` auto-creates `Membership(org_unit="dept-projet", role="project-manager" [HEAD_OF_DEPARTMENT])` -> immediately leaking cross-team authority into **MATE ROV**!

### Systemic Root Cause 6 — Hardcoded Role/Unit Codes Scattered Across 12+ Modules
At least **25 hardcoded slug literals** (`"board"`, `"executive-bureau"`, `"executive-bureau-member"`, `"team-manager"`, `"information-systems-lead"`, `"treasurer"`, `"dept-operations"`, `"logistics-coordinator"`, `"manufacturing-workshop-lead"`, `"dept-projet"`, `"project-manager"`, `"dept-media"`, `"dept-business-projects"`, etc.) are duplicated across apps, AND `OrgUnit.code`/`Role.code` on seeded records are still mutable via API!

### Systemic Root Cause 7 — Missing Revocation, Separation of Duties & Object-Level Scoping
- No `OutstandingToken` blacklisting on deactivation/exclusion/soft-close; `MembershipAdmin` changing `member` FK leaks stale `Admins` group.
- `IsFinancePlanEditorOrReadOnly` has zero object-level team scoping (any Club/FS head can delete MATE ROV budget items).
- `DocumentViewSet.create` has zero org_unit/project validation (any member can upload to `board`).
- `WorkOrder.join_project()` lets foreign heads inject themselves into MATE ROV projects & BOMs.
- `apps.assistant` RAG searches ALL `AssistantSource` passages globally with zero RBAC visibility tagging.
- Self-approval exists in `purchasing` (Operations Lead / Club Admin), `equipment` loans & certifications, `bom` approvals, `discipline` exclusions (non-superuser Club Admin can unilaterally exclude a Superuser!), and `task_management` deadline relief/blocker impact.

---

## 3. Target Global Permission Architecture

The target architecture consolidates all 14 fragmented access modules behind **one single, request-scoped, backend-authoritative authorization engine** (`apps.members.authorization.AccessContext`, cached on `request._access_context`), reusing existing models (`OrgUnit`, `Role`, `Membership`, `ProjectMember`, `MemberSubsystem`, and the 7 predefined `auth.Group`s) with **zero hardcoded IDs or role slugs**.

```mermaid
flowchart TD
    REQ["Authenticated HTTP Request (CookieJWTAuthentication -> live DB Member)"]
    CTX["Centralized AccessContext (request._access_context)<br/>Loaded once per request in O(1) queries"]
    MEM["Active Memberships (end_date IS NULL, org_unit.is_active=True)<br/>+ Active ProjectMembers + Active MemberSubsystems"]
    ROLES["Role Model Metadata:<br/>role_type, scope, permission_group, default_scope_level,<br/>is_leadership, capabilities (JSONB enum list)"]
    UNITS["OrgUnit Hierarchy:<br/>root -> club_dept/pole | technical_team -> team_board / technical_dept"]
    DEC["Unified Policy Decision:<br/>1. Explicit Deny / Stealth Gate<br/>2. Scope Boundary Check (System / Club / Team / Dept / Project / Self)<br/>3. Action + Capability Check<br/>4. Object Ownership & Separation of Duties (SoD)<br/>5. Field-Level Projection / Masking"]

    REQ --> CTX
    MEM --> CTX
    ROLES --> CTX
    UNITS --> CTX
    CTX --> DEC
```

### 3.1 Canonical Action Vocabulary
Every operation across all 20 ERP modules maps to one of **7 standardized actions** (deny-by-default unless explicitly granted):

| Action | Semantics | Examples |
|---|---|---|
| **View (`view`)** | Read list/detail records, dashboards, non-sensitive metadata | List projects, view org chart, view own profile, download visible docs |
| **Create (`create`)** | Create new domain records within authorized scope | Propose work order, file PR, create subsystem, invite member |
| **Edit (`edit`)** | Mutate existing non-terminal records within authorized scope | Update task progress, edit draft BOM line, patch own department |
| **Delete (`delete`)** | Soft-end, archive, or hard-delete unreferenced records | Soft-end membership, delete draft BOM, delete own draft lesson |
| **Approve (`approve`)** | State-transition sign-off requiring Separation of Duties (`actor != initiator/contributor`) | Validate deliverable/task, approve PR Step 1/2, approve BOM, validate lifecycle step, confirm exclusion, approve loan/excuse |
| **Manage (`manage`)** | Administrative governance, structural configuration, role/team assignment, financial custody | Manage org units/roles/memberships, assign PM, manage budgets/expenses/sponsors, configure scoring formulas, manage AI sources |
| **Export / Import (`export_import`)** | Bulk data extraction (PDF/CSV/XLSX) or structured import (Excel/PDF BOM) | Export BOM CSV/PDF, export weekly/monthly reports, import BOM PDF |

### 3.2 Five-Level Organizational Scope Model

Every permission grant is strictly bound to one or more of **5 explicit scopes**:

| Scope Level | Organizational Anchor (`OrgUnit` / Entity) | Strict Boundary Rule |
|---|---|---|
| **1. System Scope (`system`)** | Entire ERP across all clubs, teams, settings, schemas, and Django Admin | Strictly reserved for **System Administrators** (`RoleCapability.SYSTEM_ADMIN` or `is_superuser`). **Never** granted to Team Board, Department Heads, Treasurer, or Operations. |
| **2. Club Scope (`club`)** | Club-level units (`ROOT`, `GOVERNING_BODY`, `CLUB_DEPARTMENT`, `CLUB_POLE`, Club Projects) | Club-wide governance (Board, Finance/Treasurer, Operations) vs. single-department Club Head scope (`headed_club_unit_ids` + child `CLUB_POLE`s, **explicitly stopping BEFORE `TECHNICAL_TEAM` subtrees** so `dept-projet` Head does not pierce FS/ROV team isolation!). |
| **3. Technical Team Scope (`team`)** | A specific `TECHNICAL_TEAM` root (`fs-team`, `rov-team`, or any future Program team) + its child `Team Board` + its child `TECHNICAL_DEPARTMENT`s + all Programs/Parts/Subsystems/BOMs/WOs owned by that team | **Strict SEC-03 Isolation:** Formula Student Team Board authority ends at `fs-team`; MATE ROV Team Board authority ends at `rov-team`. Cross-team writes/approvals are unconditionally denied. |
| **4. Department Scope (`department`)** | A specific `CLUB_DEPARTMENT`/`CLUB_POLE` OR a specific `TECHNICAL_DEPARTMENT` (never sibling departments, never parent `TECHNICAL_TEAM`, never `executive-bureau`) | Department Heads manage ONLY their headed department(s), direct child poles/subsystems, and department-owned work orders/deliverables/BOM assemblies. |
| **5. Project / Subsystem / Self Scope (`project` / `subsystem` / `self`)** | A specific `Project` (with Program -> child Part downward rollup for Program PMs only), assigned `Subsystem`, or records owned by/assigned to `request.user` | Scoped Project Managers manage only their project (+ child Parts if Program PM). Regular Members act only on their own profile, assigned tasks/deliverables, assigned subsystems/BOM lines, and authored drafts/proposals. |

### 3.3 Dynamic Role & Capability Model (Zero Hardcoding)

To eliminate all 25+ hardcoded role/unit slugs while **preserving existing tables and avoiding duplicate permission systems**, we reuse `OrgUnit`, `Role`, `Membership`, `ProjectMember`, and the 7 `auth.Group`s with only **3 minimal additive fields**:

1. **`Role.capabilities` (`JSONField`, default=`list`, validated against `RoleCapability(TextChoices)`)** — DB-driven functional capabilities replacing all hardcoded slug checks:
   - `system.admin` — Full Club System Administrator (replaces `BOARD_UNIT` + `ADMIN_ROLES`; assigned to Board roles & IS Lead; **REMOVED from `team-manager`**).
   - `governance.bureau_position` — Explicit Executive Bureau officer seat (replaces `POSITIONS` / `bureau_positions()`).
   - `ranking.team_access` — **Team-scoped Ranking access** (automatically attached by `ProjectService.ensure_program_team_board()` to a Program's **Team Lead** and optional **Team Manager** roles ONLY; **NEVER** attached to other Team Board roles!).
   - `ranking.team_publish` — Publish team/club ranking runs within authorized scope (Team Manager / System Admin / Ranking Publish Admin as configured).
   - `finance.manage_accounting` — Budgets, Expenses, Invoices CRUD (replaces hardcoded `"treasurer"`).
   - `finance.view_all` — Read-only club-wide financial overview.
   - `procurement.approve_operations` — Step-2 Operations PR approval (replaces hardcoded `"operations-lead"`).
   - `procurement.fulfill` — Orders, batches, receiving, shipping addresses, suppliers CRUD (replaces hardcoded `dept-operations` / `"logistics-coordinator"`).
   - `sponsorship.manage` — Sponsors CRUD + sponsor contacts (replaces hardcoded `operations_staff`).
   - `inventory.manage` — Warehouse stock line & movement management (replaces hardcoded `operations_staff` + `"manufacturing-workshop-lead"`).
   - `equipment.manage` — Equipment catalog, maintenance, loan approval/return.
   - `equipment.certify` — Hazardous machine safety certification/revocation (replaces hardcoded `"manufacturing-workshop-lead"`).
   - `meetings.decide_excuses` — Excuse validation within scope (replaces hardcoded `"team-manager"`).
   - `assistant.manage_sources` — Knowledge corpus upload/indexing/deletion (replaces hardcoded `bureau_positions`).
   - *(Note: The 3 confidential global FCSS Ranking lanes remain bound to the 3 predefined Django `auth.Group`s — `Ranking Admins`, `Ranking Config Admins`, `Ranking Publish Admins` — via `Role.permission_group`, requiring no duplicate ranking role system!)*

2. **`OrgUnit.is_team_board` (`BooleanField`, default=`False`)** — Dynamically flags a technical team's Team Board org unit (set automatically by `ProjectService.ensure_program_team_board()` and seeded on `fs-team-board`), eliminating any name/slug matching like `"team-board"` or `"fs-team-board"`.
   - Any active `Membership` on an `OrgUnit` with `is_team_board=True` (with `role_type=ADMIN`) OR directly on a `TECHNICAL_TEAM` (with `role_type=ADMIN`) automatically resolves to `team_admin_unit_ids` = that `TECHNICAL_TEAM` root and its entire descendant subtree!
   - Conversely, `OrgUnit.is_system_seeded` locks `code` immutability on seeded units/roles so DB governance links cannot be silently broken.

3. **`Member.token_version` (`PositiveIntegerField`, default=`1`)** (or `permissions_updated_at` timestamp) — Embedded in JWT claims (`tv`) and verified against DB in `CookieJWTAuthentication`, paired with immediate `OutstandingToken` blacklisting on deactivation/exclusion/security revocation, guaranteeing **sub-second revocation** on account closure, role removal, or privilege demotion.

### 3.4 The Five Core User Groups (+ Justified Specialized Capability Lanes)

| Group | Dynamic Resolution Rule (No Hardcoded IDs/Slugs) | Scope | Django Operational Group | `is_staff`? |
|---|---|---|---|---|
| **1. System Administrators** | `is_superuser` OR active `Membership` with `RoleCapability.SYSTEM_ADMIN` in `role.capabilities` (and `role.role_type == ADMIN`, `org_unit.is_active == True`) | **System-wide** | `Admins` | **Yes** (`True`) |
| **2. Club Department Heads** | Active `Membership` with `role_type == HEAD_OF_DEPARTMENT` and `role.scope == CLUB` on an active `CLUB_DEPARTMENT`/`CLUB_POLE` | **Own Club Dept + child Poles** (stops before `TECHNICAL_TEAM`) | `Department Heads` *(API-enforced; no raw `/admin/` model access)* | **No** *(Proposed: remove `is_staff` from non-System-Admins!)* |
| **3. Technical Department Heads** | Active `Membership` with `role_type == HEAD_OF_DEPARTMENT` and `role.scope == TECHNICAL` on an active `TECHNICAL_DEPARTMENT` (`is_team_board=False`) | **Own Technical Dept + its Subsystems/WOs/BOM assemblies** | `Department Heads` | **No** |
| **4. Team Board Members** | Active `Membership` with `role_type == ADMIN` on an active `TECHNICAL_TEAM` OR child unit with `is_team_board == True` (excludes `SYSTEM_ADMIN` and `executive-bureau-member`) | **Entire owning `TECHNICAL_TEAM` subtree ONLY** (FS vs ROV strictly isolated) | `Team Board` *(or scoped `Department Heads` without `is_staff`)* | **No** *(NEVER System Admin!)* |
| **5. Regular Members** | Active authenticated `Member` with `role_type == MEMBER` (plus `status=ALUMNI` / `ON_LEAVE` restrictions) | **Self + Assigned Projects / Subsystems / Deliverables** | `Members` | **No** |
| **6. Specialized Capability Lanes (Orthogonal)** | Additive `Role.capabilities` flags (Treasurer, Operations/Logistics, Workshop Certifier) OR `Project.project_manager` / `ProjectMember(is_project_manager=True)` OR Lane-2 Ranking `auth.Group`s | **Strictly scoped to the specific capability/project** | Operational lane unchanged (or `Project Managers`) + additive Ranking lane | **No** *(except System Admin)* |

> **Why `is_staff = False` for Groups 2, 3, 4, 5, 6?**
> Currently, `STAFF_GROUPS = {"Admins", "Department Heads"}` grants `is_staff=True` to every Club Dept Head, Technical Dept Head, Team Board member, and Treasurer — giving them access to `/api/schema/`, `/api/docs/` (leaking all `/api/scoring/*` endpoints!), and `/admin/` (leaking ranking roles/memberships and unscoped `subsystems` CRUD). Because 100% of day-to-day workflows run through the Next.js ERP frontend and RBAC-enforced REST API, **only System Administrators (`Admins` / `is_superuser`) should hold `is_staff=True`**.

### 3.5 Inheritance, Multiple Memberships & Conflict Resolution Rules

Real ENP Racing Team members routinely hold **multiple active roles simultaneously** (e.g., an engineer is a Regular Member in `fs-electronics`, a member of `dept-media`, and a Project Manager of a Club Project; or a member is `Chief Engineer` on `fs-team-board` and also works on a subsystem). Resolution follows **5 strict, deterministic precedence rules**:

1. **Deny-by-Default:** No authenticated user has any write, approve, manage, or restricted-read privilege unless explicitly matched by an active, non-expired (`end_date__isnull=True`, `org_unit.is_active=True`, `member.is_active=True`) authorization rule.
2. **Scope-Partitioned Union (No Cross-Scope Elevation):** Multiple memberships combine **per scope**, never globally.
   - Example: Being Head of `dept-media` (Club) + Regular Member of `fs-aerodynamics` (Technical) grants Club Dept Head authority **only on `dept-media`** and Regular Member authority **only on `fs-aerodynamics`**. It NEVER grants Head rights in `fs-aerodynamics`.
   - Example: Being on `fs-team-board` + Regular Member of `rov-team` grants Team Board administration **only on `fs-team`**, never on `rov-team`.
3. **Explicit Denials Always Win Over Grants:**
   - **Self-Action / Separation of Duties (SoD) Deny:** No user (even System Admin, except explicit emergency Superuser override with mandatory audit reason) may approve/validate their own task, deliverable, PR, equipment loan, safety certification, BOM submission, expense/relief claim, disciplinary exclusion, or monthly assessment.
   - **Account State Deny:** `member.is_active=False` -> immediate global denial (`401`); `status=ALUMNI` -> read-only community/alumni profile access only (cannot hold operational leadership or create PRs/loans/tasks); `status=ON_LEAVE` -> suspends active approval/execution duties unless explicitly reinstated.
   - **Superuser Protection Deny:** Non-superuser System Admins can NEVER edit, deactivate, delete, change memberships of, or exclude a Django Superuser.
4. **Confidentiality / Stealth Isolation (Ranking Rule — Explicit Opt-In Only):**
   - Ranking & Scoring access is **strictly opt-in** and **NEVER inherited** from `Team Board`, `is_leadership`, `HEAD_OF_DEPARTMENT`, `is_staff`, or `executive-bureau-member`.
   - **Team Board Ranking Exception:** Within a technical team's Team Board:
     - **Team Lead** (mandatory Program PM, carrying `RoleCapability.RANKING_TEAM_ACCESS`) and an **assigned Team Manager** (optional role, carrying `RoleCapability.RANKING_TEAM_ACCESS` + optionally `RANKING_TEAM_PUBLISH`) have team-scoped Ranking access.
     - **All other Team Board members** (Chief Engineer, Manufacturing & Workshop Lead, any custom board role without `RANKING_TEAM_ACCESS`) receive a **Hard Stealth Deny** on EVERY Ranking & Scoring surface:
       - Backend APIs return **`404 Not Found`** (never `403 Forbidden` mentioning "ranking", "scoring", or "Team Manager").
       - `/api/auth/me/` and `/api/work/me/` omit all ranking/scoring capability keys, `scoring_cutoff_at`, and `"ranking"` from email topics.
       - `/api/work/deliverables/*` and `/api/work/work-orders/*` omit `enter_quality`, `budget_tier`, `weight`, `allocated_points`, and `rubric` for unauthorized Team Board members.
       - `/api/engagement/sheet/*`, `/api/reporting/*`, `/api/roles/*`, `/api/memberships/*`, `/api/members/*/manage/`, `/api/org-units/*/structure/`, `/api/schema/`, `/admin/`, and notifications scrub ALL ranking references.
       - **Conflict rule for dual-hatted Team Board members:** If a non-Lead/non-Manager Team Board member ALSO holds a Regular Member role (or even a Dept Head role without explicit Ranking grant), **the Team Board Ranking Stealth Rule still hides all ranking interfaces** — they cannot bypass stealth via `/ranking/me` or `/work/ranking-data`!
5. **Hierarchy Downward Rollup Rules (Program <-> Part & Org Tree):**
   - **Team Board -> Owning `TECHNICAL_TEAM` subtree:** Flows down from `TECHNICAL_TEAM` to all child `TECHNICAL_DEPARTMENT`s, Programs, Parts, Subsystems, BOMs, and Work Orders of that team. Stops strictly at the `TECHNICAL_TEAM` boundary.
   - **Program PM -> Child Parts:** Flows down from a Technical Program to its direct child Parts (`parent_project_id == program.id`) for project editing, team management, BOM management, and reporting rollups. Does NOT climb upward to `dept-projet` or sideways to sibling Programs/Teams.
   - **Club Department Head -> Child `CLUB_POLE`s ONLY:** Flows down ONLY to child `CLUB_POLE` units. **Explicitly stops at `TECHNICAL_TEAM` boundaries** so `dept-projet` Head manages the Club Project Department container and club-level coordination without overriding autonomous Technical Teams (FS / MATE ROV).
   - **Auto-Synced `executive-bureau-member` -> Informational Only:** Grants ZERO operational, financial, meeting, document, ranking, or notification privileges (used strictly for displaying the Executive Bureau roster).

### 3.6 Module-, Object-, and Field-Level Restriction Model

| Layer | Enforcement Mechanism | Concrete ERP Examples |
|---|---|---|
| **Module Layer** | DRF `permission_classes` + stealth `404` router/permission guard + capability-driven frontend sidebar | `/api/scoring/*` & `/api/ranking/*` (`404` stealth); `/api/projects/wizard/*` (System Admin); `/api/permission-groups/` (System Admin); `/api/finance/sponsorships/` (System Admin / Operations / Treasurer) |
| **Object Layer** | Queryset scoping (`get_queryset()`) + `has_object_permission()` + atomic service-layer verification | `Notification` (`member=user`); `Conversation` (`member=user`); `Document` (unit/project visibility); `BudgetBlock`/`BudgetItem` (owning team/project); `Subsystem` (owning dept/team); `BomAssembly`/`BomLine` (parent assembly + target owner match); `Member` edit (non-superuser cannot touch superuser) |
| **Field Layer** | Dynamic serializer field stripping / read-only enforcement based on `AccessContext` | `Member`: `phone`, `facebook_url`, `alumni_profile.linkedin_url` (`ContactAccess`, expanded to owning Team Board for own team); `Supplier`: contact PII; `Sponsorship`: sponsor contact PII; `PurchaseRequest`: `shipping_address` & PO financial prices; `EquipmentMaintenance`: `cost`; `Attendance`: `excuse_reason`/`excuse_note` (deciders + self only!); `Deliverable`/`WorkOrder`: `weight`, `budget_tier`, `enter_quality`, `scoring_cutoff_at`; `MemberWarning`: hide `report` FK from warned member |

### 3.7 Sensitive Approval Workflows & Separation of Duties (SoD)

| Sensitive Workflow | Initiator | Required Independent Approver(s) | Mandatory SoD / Safeguard |
|---|---|---|---|
| **Purchase Request (PR)** | Any member (own unit/project) | Step 1: Owning Unit Head / Team Board / PM -> Step 2: Operations Lead (or System Admin) | **Fix P-1:** Disable auto-approving BOTH steps by the same actor (`requester != step2_approver` above configurable threshold; Operations Lead filing for `dept-operations` requires Treasurer/System Admin co-sign). |
| **BOM Approval & Procurement** | BOM Manager / Dept Contributors | Independent BOM Approver (Team Board / System Admin / PM) | **Fix:** `approver != submitted_by`; `generate-purchase-requests` strictly requires `bom.status == APPROVED`. |
| **Subsystem Lifecycle Validation** | Assigned Engineer / PM | Owning Technical Dept Head or Team Board (`can_manage_subsystem_dept`) | **Fix:** PMs cannot disable `is_validation_step_override` or delete validation steps. |
| **Work Order / Deliverable Review & Relief** | Assigned Contributor | Owning Dept Head / Team Board (non-contributor) | **Fix:** Reviewer / relief decider / blocker impact validator must NEVER be an active contributor or claimant (`actor != claimed_by`). |
| **Equipment Loan & Safety Certification** | Member / Borrower | Workshop Certifier / Operations / System Admin | **Fix:** `approver != borrower` for loans; `certifier != target_member` for hazardous equipment certification. |
| **Disciplinary Exclusion** | System Admin / Governance Officer | Two independent System Admins (Board / President) | **Fix:** Enforce two-person rule (`proposed_by != confirmed_by`) for **all** non-superuser admins; **forbid excluding a Django Superuser**; restrict `abandon` on admin exclusions; immediately blacklist all JWTs + end `ProjectMember`/`MemberSubsystem`/`Assignment`. |
| **Manual Finance Expenses & Budgets** | Treasurer / System Admin | Immutable `FinanceAuditLog` (plus optional dual-sign above threshold) | Replace hard `DELETE /api/finance/expenses/{id}/` with audited void/reversal record. |
| **Confidential Ranking Role Assignment** | Superuser / Ranking Governance | Superuser ONLY (never via `ProjectMember.role_ref` or Wizard!) | Block `is_ranking_role` in `ProjectMemberService`, `WizardService`, and non-superuser `/api/memberships/`. |
