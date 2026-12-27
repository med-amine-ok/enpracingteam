# User Group 5: Regular Members (Club & Technical Team Members)

> **Scope:** Self (`request.user`) + directly assigned **Projects**, **Subsystems**, **Work Orders / Deliverables**, **Tasks**, and **Invited Meetings** — with read-only transparency across non-sensitive club & own-team workspaces.
> **Sub-classifications:**
> - **Active Regular Members** (`status=active`, `role_type=member`, `member_level=main | junior`, Club or Technical scope)
> - **Alumni** (`status=alumni`) — read-only community directory + own `/api/auth/me/alumni/` profile; no active operational creation/borrowing rights
> - **On Leave** (`status=on_leave`) — suspended operational execution/borrowing; read-only own profile & notifications
> **Reference Implementation:** [members/models.py](file:///c:/Users/pc/enpracingteam/backend/apps/members/models.py#L90-L131), [members/services/group_sync_service.py](file:///c:/Users/pc/enpracingteam/backend/apps/members/services/group_sync_service.py#L81-L100).

---

## 1. Identity & Membership Definition

### Current State (Code-Verified)
- Authenticated `Member` (`is_active=True`) holding only `role_type=MEMBER` (`is_leadership=False`) active memberships (or no active leadership/admin roles). Synced to Django `Members` group (`is_staff=False`).
- Note: **Charter Art. 13** restricts preparatory-class students (`PREP_1`, `PREP_2`) to `dept-media`, **but** `MemberPreferencesSerializer` (`members/serializers.py:732-760`) currently lets a member change their own `study_level` via `PATCH /api/auth/me/`!

### Identified Problems Affecting Regular Members Today
1. **HIGH — Unauthorized Document Upload & Folder Spoofing (`documents/views.py:143-166`, `documents/access.py:78`):** Any Regular Member can upload a link directly into **`board` (Board of Directors)**, **`rov-team`**, **`dept-operations`**, or the whole-team root folder with ZERO authorization check, and can `PATCH` any document they uploaded to move it into any restricted folder while retaining permanent edit/version/delete rights!
2. **HIGH — Unscoped Read Access to 2027 Financial Procurement Plan & PO Prices (`finance/api/plan_views.py:59-89`, `purchasing/serializers.py:113-135`):** Regular Members are blocked from `/api/finance/budgets/` and `/api/finance/sponsorships/`, yet can read **all 2027 FS + ROV procurement grand totals, funding gaps, secured sponsor sums, and every PO's unit/delivery/customs/DZD prices**!
3. **HIGH — Task Authors Can Delete `VALIDATED` Tasks (`tasks/views.py:85, 241`, `projects/access.py:232-239, 319-326`):** A Regular Member who created a task can **hard-delete it even after `VALIDATED`** (erasing history/deliverables) and can mutate task metadata post-validation.
4. **HIGH — Cross-Assembly BOM Line Injection & Ownership Reassignment (`bom/api/views.py:783-805, 832-867`):** An assigned subsystem engineer can inject `BomLine`s into **any other department's `BomAssembly`** on a draft BOM by passing their own `subsystem_id`, and can reassign existing lines to another department on `PATCH`. Conversely, the **frontend hides ALL BOM contributor edit controls** (`bom-workspace-page.tsx:508, 639, 831`) because it checks `can_edit_dept` instead of `can_contribute`!
5. **HIGH — Unilateral `fully_blocked` Disruption Across Any Team (`task_management/views.py:1007`):** Any Regular Member can report an `impact="full"` blocker on **any** official Deliverable in any team (even one they don't belong to), flipping `execution_state` to `fully_blocked`!
6. **HIGH — Confidential Proposal Leaks in `task_management` (`views.py:984, 1318, 1341`):** Regular Members see private unapproved Deliverable proposals via `/api/work/activity/` and blockers on unapproved proposals via `/api/work/blockers/` and `/api/work/search/`.
7. **HIGH — Unscoped Global AI Assistant RAG (`assistant/answering.py:31-37`):** Any Regular Member asking the Assistant can extract verbatim text from any document uploaded to `AssistantSource` (including confidential financial/governance docs uploaded by Treasurer/Admins), with no dedicated LLM rate limit (`120/min` DoS vector).
8. **HIGH — Ranking Data Exposure Gaps:**
   - `/api/ranking/members/{self_id}/` exposes the Department Head's private `assessment.note` and `assessed_by` to the member (`ranking/views.py:147-152`), even though `/api/ranking/me/` intentionally omits it.
   - `/api/work/deliverables/{id}/` emits `"enter_quality": false` in `rights` to every Regular Member (`task_management/serializers.py:581, 1062`).
   - `/api/documents/{id}/versions/{vid}/download/` allows downloading `REJECTED` document versions (`documents/views.py:228`).
   - `/api/discipline/warnings/` exposes `report` FK integer ID to the warned member, revealing whether a confidential breach report exists (`discipline/serializers.py:61`).
   - `/api/purchasing/requests/` lets any member file PRs against `dept-projet` or `enp-racing-team` (ROOT) via ancestor chain (`purchasing/access.py:93-106`).
9. **MEDIUM — Volunteering Cross-Department Spoofing (`engagement/views.py:289`):** Any Regular Member can list arbitrary members from other teams in `participant_ids` without consent; once their own head validates, it marks Charter Art. 21 volunteering complete for those unrelated participants.
10. **MEDIUM — Frontend UX Bugs on Direct URLs:** Unguarded forms at `/stock/new`, `/workshop/new`, `/discipline/report`, `/discipline/new`, `/tasks/new?project=X`; infinite skeleton at `/ranking/team`; Org Chart member links clicking peers trigger `403` at `/members/[id]`.

### Target Definition
- Active authenticated `Member` (`is_active=True`, `status=active`) holding `role_type=MEMBER` membership(s) in Club and/or Technical units (`Members` Django group, `is_staff=False`).
- **`status=ALUMNI`:** Strictly read-only access to Directory, Org Chart, Public Documents/Lessons, Assistant (public corpus), Notifications, own Profile, and editable own Alumni Profile (`/api/auth/me/alumni/`). Denied all active operational writes (tasks, WOs, PRs, loans, reservations, volunteering, BOM).
- **`status=ON_LEAVE`:** Read-only access to own Profile, Notifications, Directory, Org Chart, and assigned history; suspended from creating PRs, borrowing equipment, or mutating operational records until reinstated.

---

## 2. Responsibilities

- Maintain own profile preferences (language, race number, email preferences, alumni profile if Alumni).
- Execute assigned Deliverables, Legacy Tasks, and Milestones; log progress; submit work evidence; declare blockers on own assigned work; claim deadline relief when blocked.
- Propose Work Orders, Deliverables, and Dependencies for review by their department head.
- Contribute BOM Lines and P/M/F/T Cost Items for their explicitly assigned Subsystem(s) on draft BOMs.
- Tick **non-validation** lifecycle steps on their explicitly assigned Subsystem(s).
- Participate in invited meetings (check-in, request excuse with reason/note, tick assigned action items).
- Request Purchase Requests strictly for their own direct unit or assigned project/subsystem.
- Reserve and request loans on Workshop Equipment (when certified for hazardous equipment).
- Upload documents and lessons strictly into their own units/projects; log personal volunteering, training wishes, and goal progress; respond to own disciplinary warnings.

---

## 3. Permissions by Module (Current vs. Target)

| Module | Current Behavior | Target Permissions | Scope | Key Restrictions & Safeguards |
|---|---|---|---|---|
| **Members & Directory** | View active members (contacts masked except self); Edit own preferences (`PATCH /api/auth/me/` — lets user change `study_level`!). | **View** active directory (own contacts only; others' `phone`/`facebook_url`/`linkedin_url` masked); **Edit** own preferences (non-charter fields) & own Alumni Profile (if Alumni). | **Self / Public Directory Read** | Lock `study_level` if preparatory restriction applies (or revalidate Charter Art. 13 on change). Zero access to `/api/members/add/`, `/manage/`, `/api/memberships/` write, or inactive accounts. |
| **Org Units & Roles** | View Org Chart, unit members, project structure (**leaks ranking roles on structure endpoint!**), non-ranking Roles. | **View** Org Chart & non-ranking Roles only. | **Read-only** | Ranking roles/memberships strictly scrubbed from all endpoints; zero write access; no `/api/permission-groups/`. |
| **Projects** | View all projects, rosters, subsystems. | **View** Club & Technical project directory/details (read-only). | **Read-only** | Zero Create, Edit, Delete, Team Management, or Wizard access. |
| **Subsystems** | View all subsystems & histories; tick non-validation steps on assigned subsystems. | **View** subsystems (own history + project structure); **Edit (tick non-validation steps ONLY)** on explicitly assigned `MemberSubsystem`s. | **Assigned Subsystem** | Cannot tick validation gates, change status, configure steps, create/delete subsystems, or modify assignments. |
| **BOM** | View & export all BOMs (**BUG:** can inject lines into foreign assemblies & reassign ownership; frontend hides contributor controls!). | **View** own-team/project BOMs; on **draft** BOMs, **Create, Edit, Delete** Lines & P/M/F/T Cost Items strictly inside assemblies belonging to their assigned `MemberSubsystem`s (with matching UI `can_contribute` flag!). | **Assigned Subsystem** (Draft BOMs only) | Cannot inject lines into other departments' assemblies, cannot change `owner_org_unit`/`subsystem` ownership, cannot edit sections/assemblies/workflow/Rate Catalog, cannot generate PRs. Restrict BOM CSV/PDF exports to project/team members (or authorized viewers). |
| **Tasks (Legacy) & Work (`task_management`)** | View all tasks & official WOs/Deliverables (**BUG:** leaks proposal blockers/activity; author can delete `VALIDATED` tasks; can file `fully_blocked` blockers on foreign teams!). | **View** official own-unit/project work & own proposals; **Create** proposals (WOs, Deliverables, Dependencies) within own unit/project; **Edit / Submit** on assigned Tasks/Deliverables/Milestones; **Declare Blockers** ONLY on assigned/involved items. | **Assigned / Own Proposals** | Cannot delete `SUBMITTED`/`VALIDATED` tasks; cannot edit metadata after submission; cannot estimate, validate, review, assign, approve proposals, or see `budget_tier`/`weight`/`allocated_points`/`scoring_cutoff_at`/`enter_quality`. |
| **Ranking & FCSS Scoring** | FCSS `/api/scoring/*`: **`404` stealth (PASS)**; Legacy `/api/ranking/*`: sees own score (`me`), `members/{self}` (**leaks head's private `assessment.note`!**), and proposes contributions. | **FCSS Scoring (`/api/scoring/*`):** Hard **`404` stealth** (zero visibility, `enter_quality` omitted). **Legacy Monthly Ranking:** View own published/provisional summary (`/ranking/me`) & propose contributions (if retained as club-wide member feature; **strip head's private `assessment.note` & `assessed_by` from self view**; block `/ranking/team` cleanly without infinite skeleton!). *(Note: if club adopts strict hidden ranking for all non-designated users, `/ranking/*` follows the same `404` stealth gate.)* | **Self Only** | Zero access to team ranking tables, others' scores, assessments, or FCSS scoring. |
| **Reporting** | `403` on Dashboard & Weekly/Monthly reports. | **Denied (`403`).** | **None** | No `/team` dashboard or executive reports. |
| **Discipline** | View own standing, own warnings (**leaks `report` FK ID!**), own confirmed exclusions; respond to own warning. | **View** own standing, own warnings (`report` FK hidden!), own confirmed exclusions; **Edit (respond)** to own warning. | **Self** | Cannot file breach reports, issue warnings, see unconfirmed exclusions, or see anyone else's discipline records. |
| **Engagement** | View own sheet, update own goal progress, wish/withdraw own trainings, organise/delete own volunteering (**BUG:** can add arbitrary participants from other teams!). | **View** own sheet/goals/trainings/volunteering; **Create/Edit** own goal progress, own training wishes, own volunteering proposals (restricted to own unit/project or opt-in consent). | **Self** | Cannot set own goals, validate own volunteering, plan/follow trainings, or view others' member sheets. |
| **Meetings** | View invited/organised meetings, check-in, ask excuse, view own presence, tick assigned actions. (**Note:** if regular member is meeting organiser, sees all invitees' private medical/family excuse notes!) | **View** invited/organised meetings & own presence; **Create/Edit** check-in, own excuse request, tick assigned actions. | **Invited / Self** | Cannot schedule/edit/cancel meetings or view other invitees' private `excuse_reason`/`excuse_note` (even if organiser — excuse privacy reserved to excuse deciders & self!). |
| **Documents & Knowledge Base** | View whole-team + own unit/project docs (**BUG:** can download `REJECTED` versions & can upload/move docs into `board` or any restricted folder!). | **View/Download** (approved versions only) whole-team public + own unit/project docs & lessons; **Create/Edit/Delete** own uploads strictly within own direct units/assigned projects (never `board`/foreign units). | **Own Unit / Project / Self** | Strictly validate `org_unit`/`project`/`subsystem` on create & update; block `REJECTED` version downloads; restrict URL schemes/domains if configured. |
| **Purchasing** | View all PRs (**exposes PO prices!**); file PRs for own unit (**+ ROOT/dept-projet via ancestor bug!**); cancel own pre-order PR. | **View** own PRs & non-sensitive unit PR status (financial unit/customs/DZD prices masked); **Create** PRs strictly for direct own unit or assigned subsystem/project (never ROOT); **Edit/Cancel** own pre-approval PRs. | **Own Unit / Self** | No approvals, ordering, receiving, supplier contacts/writes, or shipping addresses. |
| **Inventory & Equipment** | View all stock & movements; view all equipment & week calendar; reserve/borrow equipment (if certified); cancel own reservation/loan. | **View** stock availability & equipment catalog/calendar; **Create/Cancel** own equipment reservations & loan requests (subject to active safety certification & `status=active`). | **Self / Read-only** | Cannot mutate stock, equipment, maintenance (costs hidden), approve loans, or certify users. |
| **Finance (Accounting + Budget Plan)** | Accounting: blocked (`403`/empty). **BUG:** `/api/finance/plan/*` GET endpoints expose ALL 2027 FS + ROV budgets, contingency & sponsor totals! | **Denied (`403`/empty)** on Accounting Budgets, Expenses, Sponsorships, AND `/api/finance/plan/*` financial totals. | **None** | Regular Members have zero financial visibility across both Finance Accounting and Procurement Budget Plan. |
| **Communication & Assistant** | Own notifications (`NO IDOR`); Assistant chat (**BUG:** global unscoped RAG + `120/min` LLM DoS!). | **View/Manage** own notifications; **Use** Assistant chat strictly filtered to `visibility="public"` (+ own unit/team non-confidential sources) with dedicated LLM rate limit (e.g. `15/min`). | **Self** | Zero access to Assistant sources management (`403`). |
| **Administration** | Denied (`is_staff=False`). | **Denied (`403`/`404`).** | **None** | No `/admin/roles`, `/admin/`, `/api/schema/`, or `/api/docs/`. |

---

## 4. Frontend Visibility

- **Sidebar Navigation:** Sees Home, Profile, Notifications, Directory (no Add/Edit/Delete buttons), Org Chart (read-only; peer links disabled since `/members/[id]` is self-only), Engagement (own tabs only; no `/engagement/team`), Discipline (own warnings + charter rules only; no Report/Issue buttons), Projects (read-only), Subsystems (non-validation step ticks on assigned subsystems), BOM (add/edit/delete lines & cost items strictly on assigned subsystems in draft BOMs), Tasks, Work (proposals + assigned deliverables), Meetings (invited only; no New/Excuses), Documents & Lessons (upload restricted to own units/projects), Assistant (chat only; no Sources), Workshop (reserve/borrow; no Loans Queue or Add Equipment), Purchasing (request for own unit; no Approve/Order/Suppliers write), Stock (read-only; no Add Line).
- **Hidden Modules:** `/admin/roles`, `/team`, `/team/reports`, `/scoring/*`, `/projects/wizard`, `/projects/new`, `/finance/*`, `/meetings/new`, `/meetings/excuses`, `/assistant/sources`, `/workshop/loans`, `/workshop/new`, `/stock/new`, `/discipline/report`, `/discipline/new`, `/engagement/team`, `/admin/`, `/api/docs/`.
  - *(For `/ranking/*`: either self-only `/ranking` + `/ranking/contributions` with `/ranking/team` cleanly hidden/blocked, or completely hidden if the ERP adopts club-wide Ranking confidentiality.)*
