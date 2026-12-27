# User Group 1: System Administrators (Club System Admins)

> **Scope:** System-wide across the entire ENP Racing Team ERP (Club, all Technical Teams, Governance, Infrastructure, Role/Org Administration).
> **Reference Implementation:** [members/access.py](file:///c:/Users/pc/enpracingteam/backend/apps/members/access.py#L42-L93), [members/permissions.py](file:///c:/Users/pc/enpracingteam/backend/apps/members/permissions.py#L18-L31), [group_sync_service.py](file:///c:/Users/pc/enpracingteam/backend/apps/members/services/group_sync_service.py#L228-L252).

---

## 1. Identity & Membership Definition

### Current State (Code-Verified)
A user is treated as a Club System Administrator (`is_club_admin(user)` / `is_club_system_admin(user)`) if ANY of the following holds:
1. `user.is_superuser == True` (Django Superuser — highest tier, protected against non-superuser edits/deletions).
2. `user.groups.filter(name="Admins").exists()`.
3. Active `Membership` (`end_date__isnull=True`) matching `governing()` (`members/access.py:59-65`):
   - ANY active membership in `org_unit__code="board"` (`president`, `vice-president`, `board-member`), **OR**
   - ANY active membership with `role__code__in=("team-manager", "information-systems-lead")`.

### Identified Problems in Current Definition
1. **CRITICAL — `team-manager` Leakage (`members/access.py:46`, `group_sync_service.py:242`):** Seeded Formula Student Team Manager (`imane-lounis` on `fs-team-board`) holds `role__code="team-manager"`, which silently grants full **System Administrator** privileges over the entire Club, MATE ROV, Finance, Discipline, and Roles — violating the rule that *Team Board administration never implies System Administration*.
2. **CRITICAL — Unrestricted `board` Unit Wildcard (`members/access.py:63`, `group_sync_service.py:240`):** `governing()` matches `org_unit__code="board"` without checking `role.role_type == ADMIN`. Assigning ANY `MEMBER` or ranking role to `board` immediately grants full System Admin rights.
3. **HIGH — Non-Superuser Club Admins Can Exclude a Superuser (`discipline/views.py:279-297`):** While `members/access.py:249` blocks non-superusers from editing/deleting a Superuser at `/api/members/<pk>/manage/`, `ExclusionViewSet` has NO superuser protection AND bypasses the two-person confirmation rule for `is_admin`.
4. **HIGH — Non-Superuser Club Admins Bypass Ranking Confidentiality (`members/views.py:1006-1124, 1184`):** Although `/api/memberships/` hides other users' ranking memberships from non-superuser Club Admins, Club Admins can view ranking roles (`/api/roles/`), view `/api/permission-groups/`, and assign `ranking-admin` / `ranking-config-admin` / `ranking-publish-admin` **to themselves** via `POST /api/memberships/` or `POST /api/members/<self>/manage/memberships/`.
5. **HIGH — Non-Superuser Club Admins Mutate `Season.scoring_cutoff_at` (`task_management/views.py:154-162`):** Violates Policy D-3 separation between operational admins and confidential scoring config.
6. **MEDIUM — Superuser Membership Tampering via `/api/memberships/` (`members/views.py:1006-1163`):** `MembershipService` lacks the `target.is_superuser and not actor.is_superuser` guard enforced in `MemberManageView`.

### Target Definition (Dynamic — Zero Hardcoded Slugs)
Two clean sub-tiers inside System Administrators:
- **Tier 1A — Superuser (`is_superuser=True`):** Root platform owner. Exclusive authority over: Django Superuser account changes, assigning/revoking confidential global Ranking Governance roles (`Ranking Admins`, `Ranking Config Admins`, `Ranking Publish Admins`), emergency post-activation Work Order overrides (`budget_tier`, `weights`, `official_dates`), and system-level Django Admin permissions (`is_staff`, `is_superuser`, `groups`).
- **Tier 1B — Club System Administrator (`RoleCapability.SYSTEM_ADMIN`):** Active membership (`end_date__isnull=True`, `org_unit.is_active=True`) where `role.role_type == ADMIN` AND `"system.admin" in role.capabilities` (seeded on Club `President`, `Vice President`, `Board Member`, and `Information Systems Lead` ONLY — **explicitly REMOVED from `team-manager`**). Synced to Django `Admins` group with `is_staff=True`.

---

## 2. Responsibilities

- Maintain the club-wide organizational tree (`OrgUnit`s across Root, Governing Bodies, Club Departments/Poles, and Technical Teams).
- Manage the canonical Role catalog and permission group bindings (operational roles).
- Onboard, edit, transfer, and offboard members across all club units and technical teams; assign Club Board and Executive Bureau positions.
- Create and launch new Technical Programs & Club Projects via the Project Creation Wizard; oversee cross-team portfolio health.
- Governance oversight over Finance, Purchasing, Inventory, Equipment, Documents, Knowledge Base, AI Assistant corpus, Meetings, Engagement, Reporting, and Disciplinary Councils/Exclusions.
- Maintain OpenAPI documentation (`/api/schema/`, `/api/docs/`) and Django Admin (`/admin/`).

---

## 3. Permissions by Module (Current vs. Target)

| Module | Current Behavior | Target Permissions | Scope | Key Restrictions & Safeguards |
|---|---|---|---|---|
| **Members & Directory** | View all (incl. inactive, all contacts); Create/Invite; Edit anyone except Superuser; Delete/soft-close anyone except self & Superuser; Manage all memberships (missing Superuser guard on `/api/memberships/`). | **View, Create, Edit, Delete (soft-close), Manage** all non-superuser members & memberships. | **System** | Cannot edit/deactivate/delete/modify memberships of a Superuser (unless Superuser). Cannot delete own account. Soft-close must immediately blacklist all `OutstandingToken`s & bump `token_version`. |
| **Org Units & Roles** | Full CRUD on `OrgUnit` & `Role`; view 7 permission groups. Seeded `code` mutable! | **View, Create, Edit, Delete** unreferenced non-seeded roles & org units; view permission groups. | **System** | `code` immutable on `is_system_seeded=True` records. Only Superuser may create/edit/assign Ranking Governance roles (`permission_group` in `RANKING_GROUPS`). |
| **Projects & Wizard** | Full CRUD, Delete (if unblocked), Wizard bootstrap/drafts/commit, Manage all teams, Designate/Swap PM anywhere. | **View, Create, Edit, Delete, Manage** all Club & Technical Projects + Wizard. | **System** | Non-superuser admins see only own Wizard drafts (Superuser sees all). Wizard blocks referencing Ranking roles. |
| **Subsystems** | Full CRUD, Lifecycle global catalog CRUD, Clone Blueprint, Status, Validate Steps, Engineer assignments across all teams. | **View, Create, Edit, Delete, Approve (validate steps), Manage** all subsystems & global lifecycle steps. | **System** | Respects PROTECT integrity on active tasks/telemetry/BOMs. |
| **BOM** | Full Manager + Approver + Procurement + Global & Project Rate Catalog CRUD + Export PDF/CSV across all projects. | **View, Create, Edit, Delete (draft), Approve, Manage, Export/Import** across all projects & global rate catalog. | **System** | **SoD:** Cannot self-approve a BOM they submitted (`actor != submitted_by`); `generate-purchase-requests` requires `status == APPROVED`. |
| **Tasks (Legacy) & Work Orders (`task_management`)** | Full Head/Validator powers over all departments; Manage Seasons (`scoring_cutoff_at` writable!); Superuser-only emergency active-WO overrides. | **View, Create, Edit, Delete, Approve, Manage** operational work across all departments. | **System** | **SoD:** Cannot validate own submission or self-approve own relief/blocker impact. **Policy D-3:** Non-superuser System Admins **cannot** read/write `scoring_cutoff_at` or confidential FCSS scoring unless explicitly granted a Ranking role. |
| **Ranking (`apps.ranking`) & FCSS Scoring (`/api/scoring/*`)** | *Inconsistent:* Full club-wide access to legacy `/api/ranking/*` (assess + publish), `404` on FCSS `/api/scoring/*` EXCEPT `200` on `/quality-inputs/` for `led_unit_ids` + can self-assign ranking roles! | **Legacy Ranking:** Club-wide governance oversight (or unified under Policy D-3). **FCSS Scoring (`/api/scoring/*`):** Strictly Superuser + explicit Ranking Governance roles (operational System Admin does NOT bypass Policy D-3 or self-assign Ranking roles!). | **System (Operational) / Explicit Opt-in (Confidential Scoring)** | Non-superuser System Admins cannot self-assign `ranking-*` roles or view others' ranking memberships. Superuser holds ultimate break-glass access. |
| **Reporting** | Full club-wide Dashboard, Weekly & Monthly reports, PDF/XLSX exports, automated weekly email. | **View, Export** club-wide operational reports & dashboards. | **System** | Score columns in exports gated by Ranking authorization; XLSX export formula-neutralized. |
| **Discipline** | Full club-wide reports, warnings, councils, cancel warnings, propose & confirm exclusions (**currently bypasses 2-person rule & can exclude Superuser!**). | **View, Create, Approve, Manage** club-wide discipline & exclusions. | **System** | **Fix:** Enforce two-person confirmation (`proposed_by != confirmed_by`) for all non-superuser System Admins; **forbid excluding a Superuser**; full cleanup + JWT blacklist on confirm. |
| **Engagement** | Full club-wide member sheets, goals, trainings, volunteering validation, charter issues. | **View, Create, Edit, Approve, Manage** across club. | **System** | Cannot self-set goals or self-validate volunteering. Member sheet ranking card gated by Ranking authorization. |
| **Meetings** | Full club-wide schedule, edit, cancel, run, attendance, minutes, actions, excuse decisions, presence. | **View, Create, Edit, Approve (excuses), Manage** club-wide. | **System** | Cannot decide own excuse; `kind=council` protected against manual forgery/downgrade. |
| **Documents & Knowledge Base** | Full view, download, upload, edit, version, delete across all folders & lessons. | **View, Create, Edit, Delete, Manage** all documents & lessons. | **System** | Rejected versions blocked from download. |
| **Purchasing** | Full view, PR create, Step 1 + Step 2 approve (**auto-approves both steps!**), order, batch, receive, suppliers CRUD, shipping addresses. | **View, Create, Edit, Approve, Manage** club-wide. | **System** | **SoD:** Prevent single-actor end-to-end self-approval (`requester != final_approver`) above threshold. |
| **Inventory & Equipment** | Full stock CRUD/movements; full equipment CRUD, maintenance, loan approve/refuse/return, safety certification/revocation. | **View, Create, Edit, Approve, Manage** club-wide. | **System** | **SoD:** Cannot self-approve own equipment loan or self-certify on hazardous equipment. |
| **Finance (Accounting + Budget Plan)** | Full budgets, expenses (hard-delete!), invoices, sponsorships CRUD + contacts, full Budget Plan CRUD across all teams. | **View, Create, Edit, Manage** budgets, expenses, invoices, sponsors, and all budget plans. | **System** | Replace hard-delete of manual expenses with audited void/reversal; SSRF guard on `photo_url`. |
| **Communication & Assistant** | Own notifications; Assistant sources CRUD/reread + global chat. | Own notifications; **Manage** Assistant sources (with visibility scope tagging on sources). | **System** | Must tag uploaded Assistant sources with visibility scope (`public`, `leaders`, `finance`, `team:<id>`) so confidential uploads never leak via RAG chat. |
| **Telemetry & Administration** | Django Admin `/admin/`, `/api/schema/`, `/api/docs/` (`is_staff=True`). | **Exclusive** access to `/admin/`, `/api/schema/`, `/api/docs/`, and `telemetry` Admin. | **System** | Restrict `/api/schema/` and `/api/docs/` from `IsAdminUser` (`is_staff`) to `IsClubSystemAdmin`. |

---

## 4. Explicit Restrictions & Dependencies

- **Cannot touch Superusers:** Non-superuser System Admins cannot edit, change email/password, alter memberships, deactivate, delete, or exclude any `is_superuser=True` account.
- **Cannot self-escalate to Confidential Ranking:** Under Policy D-3, operational System Admin status (Board / IS Lead) does NOT imply confidential FCSS Ranking Admin access, nor may a non-superuser System Admin assign `ranking-*` roles to themselves or others.
- **Separation of Duties:** Must respect independent approval rules for exclusions (2-person rule), BOM approvals, deliverable reviews, equipment loans/certifications, and high-value PRs.
- **Dependencies:** Depends on `Role.capabilities` (`system.admin`), immutable `is_system_seeded` codes, and `GroupSyncService` keeping `Admins` group + `is_staff=True` strictly synced on membership creation/ending.

---

## 5. Frontend Visibility

- **Sidebar Navigation:** Sees all operational & administrative modules: Home, Profile, Notifications, Directory, Org Chart, **Roles Admin (`/admin/roles`)**, **Team Dashboard & Reports (`/team`, `/team/reports`)**, Engagement, Discipline, Projects (+ **Wizard**), Subsystems, BOM (+ **Global Rate Catalog**), Tasks, Work, Meetings (+ **Excuses**), Documents & Lessons, Assistant (+ **Sources**), Workshop (+ **Loans** & **Add Equipment**), Purchasing (+ **Suppliers** & **Order Batches**), Stock (+ **Add Line**), Finance (+ **Expenses**, **Sponsors**, **Budget Plan**).
  - **Scoring (`/scoring/*`):** Visible ONLY to Superuser or System Admin who *also* explicitly holds a Ranking Governance role.
  - **Monthly Ranking (`/ranking/*`):** Visible if authorized by club ranking governance policy (hidden if non-ranking operational admin under strict Policy D-3 unification).
- **Dashboard & Actions:** Sees global club KPIs, all management buttons ("New Unit", "Edit Unit", "Add Member", "Edit Member", "Delete Member", "New Project Wizard", "Manage Team", "Manage Sources", "Export Weekly/Monthly Reports").
- **Read-Only vs. Editable:** Full read/write across all operational modules, with UI disabling self-approval actions and Superuser edit/delete buttons when caller is non-superuser.
