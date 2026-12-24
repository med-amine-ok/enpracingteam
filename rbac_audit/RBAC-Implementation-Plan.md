# ENP Racing Team ERP — Phased Global RBAC Implementation Plan

> **STATUS: APPROVED BY USER (2026-12-24) — CONFIRMED DECISIONS:**
> 1. `team-manager` strictly in **Group 4B** (FS Team Board Admin + FS Team Ranking + FS Excuses, `is_staff=False`; zero Club System Admin privileges).
> 2. **Option B — Strict Club-Wide Confidentiality:** `404` stealth on ALL `/ranking/*` and `/scoring/*` interfaces for everyone except System Superusers, Group 6E Ranking Governance roles, Team Leads (4A), and Assigned Team Managers (4B). Regular Members and Department Heads have ZERO ranking access, including self-ranking.
> 3. **System Administrators only receive `is_staff=True`:** All other groups receive `is_staff=False`; `/api/schema/` and `/api/docs/` protected by explicit `IsClubSystemAdmin` authorization.
>
> **Architecture Principles:**
> - **Zero Hardcoding:** Eliminate all 25+ hardcoded role/unit slugs via DB-backed `Role.capabilities` and `OrgUnit.is_team_board` — reusing existing `OrgUnit`, `Role`, `Membership`, `ProjectMember`, and 7 `auth.Group` models without introducing duplicate permission systems.
> - **Backend as Single Source of Truth:** Every authorization check, scope boundary, field mask, and `404` stealth gate lives in the backend; frontend UI strictly reflects backend capability payloads.
> - **Security-First Sequencing:** Stop all Critical privilege escalations and data leaks in Phase 1 before refactoring global capabilities and UI visibility.
> - **Backward Compatibility:** Preserve existing API contracts, live seeded members, historical records, and tests across every phase.

---

## Execution Overview & Dependency Graph

```mermaid
flowchart LR
    P1["Phase 1<br/>Critical Security Patches<br/>& Dependency Audit"]
    P2["Phase 2<br/>Global Roles, Capabilities<br/>& AccessContext Engine"]
    P3["Phase 3<br/>Inheritance, SoD &<br/>Team Board Stealth Rules"]
    P4["Phase 4<br/>Backend Authorization<br/>Across All 20 Apps"]
    P5["Phase 5<br/>Frontend Visibility,<br/>Nav & UI Parity"]
    P6["Phase 6<br/>Safe Additive DB<br/>Migrations & Constraints"]
    P7["Phase 7<br/>Existing-User<br/>Compatibility & Cutover"]
    P8["Phase 8<br/>Security, Stealth &<br/>Regression Testing"]

    P1 --> P6
    P6 --> P2
    P2 --> P3
    P3 --> P4
    P4 --> P5
    P4 --> P7
    P5 --> P8
    P7 --> P8
```

*(Note: Phases are numbered 1–8 matching the required governance roadmap; during execution, additive schema migrations in Phase 6 are applied before Phase 2 code activates the new columns so every deployment stays zero-downtime and rollback-safe.)*

---

## Phase 1 — Existing Architecture Stabilization & Emergency Security Patches

### Objectives
Close all **Critical privilege escalations, cross-team escapes, and admin bypasses** immediately without changing public API shapes, stabilizing the dependency graph for the unified RBAC refactor.

### Prerequisites
- Approval of this implementation plan.
- Clean green baseline test run (`manage.py test` + `vitest run`).

### Affected Files & Exact Changes
1. **`backend/apps/projects/services/project_member_service.py` & `backend/apps/projects/serializers.py`:**
   - Reject `is_ranking_role(role_ref)` unconditionally in `ProjectMemberWriteSerializer`, `ProjectMemberUpdateSerializer`, and `ProjectMemberService.add_member/update_member` (**fixes SEC-C01**).
   - Reject `role_type in (ADMIN, HEAD_OF_DEPARTMENT)` or `permission_group in ("Admins", "Department Heads")` unless caller is `IsClubSystemAdmin` (and even then, never elevate `Ranking*` via `ProjectMember`).
2. **`backend/apps/members/services/group_sync_service.py` & `backend/apps/task_management/access.py`:**
   - Remove `ProjectMember.role_ref` from elevating `Ranking*` or `Department Heads` Django groups (**fixes SEC-C01**).
   - Remove `"Department Heads"` from `STAFF_GROUPS` so only `"Admins"` receives `is_staff=True` (**fixes SEC-C07 & SEC-M03**).
   - Add `end_date__isnull=True` to all active `ProjectMember` lookups.
3. **`backend/apps/projects/services/project_service.py` (`give_manager_role`):**
   - Stop auto-creating `Membership(org_unit=dept-projet, role=project-manager [HEAD_OF_DEPARTMENT])` when designating a PM (**fixes SEC-C02**). Project Manager authority derives solely from `Project.project_manager` & `ProjectMember(is_project_manager=True)`.
4. **Exclude `executive-bureau-member` Everywhere (**fixes SEC-C03**):**
   - `backend/apps/finance/access.py:58` (`_memberships`)
   - `backend/apps/meetings/access.py:49-56` (`_memberships` — also fixes `documents/access.py`!)
   - `backend/apps/projects/access.py:60-71` (`led_unit_ids` — also fixes `ranking/access.py` & `purchasing/access.py`!)
   - `backend/apps/task_management/access.py:42-56` (`led_unit_ids`)
   - `backend/apps/communication/notify.py:549-564` (`unit_leaders`)
5. **Superuser & Ranking Assignment Hardening (**fixes SEC-C05, SEC-C06, SEC-C09, SEC-H02, SEC-H03, SEC-H04**):**
   - `backend/apps/discipline/views.py` & `workflow.py`: block non-superusers from excluding `member.is_superuser`; enforce 2-person rule (`proposed_by != confirmed_by`) for all non-superuser System Admins; block non-System-Admins from abandoning System Admin exclusions.
   - `backend/apps/members/services/membership_service.py` & `views.py`: block non-superusers from editing/ending a Superuser's memberships or creating/assigning/ending `is_ranking_role` roles; require `role.role_type == ADMIN` in `governing()`.
   - `backend/apps/members/serializers.py` & `access.py`: strip `is_ranking_role` from `MemberManageSerializer.get_memberships()` and block `can_end()` on ranking memberships unless `is_superuser`.
   - `backend/apps/members/admin.py`, `subsystems/admin.py`, `task_management/admin.py`, `config/settings.py`: restrict `SPECTACULAR_SETTINGS["SERVE_PERMISSIONS"]` to `IsClubSystemAdmin`; make `MembershipAdmin.member` read-only on change (and track `old_member_id` in `pre_save`); add `is_active` to `MemberAdmin.permission_fields`; enforce `is_club_system_admin` in `subsystems/admin.py` and `task_management/admin.py`.

### Risks & Safeguards
- **Risk:** Removing `is_staff=True` from `Department Heads` blocks Dept Heads who previously opened `/admin/`.
- **Safeguard:** Audit confirms 100% of Dept Head workflows already exist in the Next.js ERP UI (`/directory`, `/subsystems`, `/work`, `/projects`); System Admins retain full `/admin/` access.

### Acceptance Criteria
- Regression tests prove: (a) PM/Team Board cannot self-assign `ranking-*` or `Department Heads` via `ProjectMember`; (b) designating an FS Part PM creates zero `dept-projet` memberships; (c) `executive-bureau-member` grants zero Finance/Document/Meeting/Ranking/Notification access; (d) non-superuser System Admin cannot exclude a Superuser or self-confirm an exclusion; (e) Dept Heads & Team Board receive `403` on `/admin/` and `/api/schema/`.

---

## Phase 2 — Global Roles, Groups, Dynamic Capabilities & Scopes

### Objectives
Replace all 25+ hardcoded role/unit slugs with a **single centralized `AccessContext` engine** (`backend/apps/members/authorization.py`) driven dynamically by `Role.capabilities`, `OrgUnit.is_team_board`, and the 5-level scope model.

### Prerequisites
- Phase 1 complete and Phase 6 additive schema columns (`Role.capabilities`, `OrgUnit.is_team_board`, `Member.token_version`) migrated.

### Affected Files & Exact Changes
1. **`backend/apps/members/models.py`:**
   - Add `RoleCapability(models.TextChoices)` enum (`system.admin`, `governance.bureau_position`, `ranking.team_access`, `ranking.team_publish`, `finance.manage_accounting`, `finance.view_all`, `procurement.approve_operations`, `procurement.fulfill`, `sponsorship.manage`, `inventory.manage`, `equipment.manage`, `equipment.certify`, `meetings.decide_excuses`, `assistant.manage_sources`).
   - Add `OrgUnit.club_descendant_ids()` (descends ONLY into `CLUB_POLE` / non-`TECHNICAL_TEAM` children — **fixes SEC-C10**!).
   - Add `OrgUnit.is_team_board` boolean and `Role.capabilities` validated JSONField.
2. **NEW `backend/apps/members/authorization.py` (`AccessContext`):**
   - Request-cached singleton (`access_context_for(request)` on `request._access_context` — eliminates `request._work_access` collision **SEC-M11**!).
   - Loads active memberships (`end_date__isnull=True, org_unit__is_active=True`), active open `ProjectMember`s (`is_active=True, end_date__isnull=True, project__status__in=OPEN`), open `managed_projects`, and active `MemberSubsystem`s in O(1) queries.
   - Computes cleanly:
     - `is_superuser`, `is_system_admin` (`RoleCapability.SYSTEM_ADMIN` + `role_type=ADMIN` — **decouples `team-manager`**, **fixes SEC-C04**!)
     - `club_headed_unit_ids` (own Club depts + child Poles ONLY, stopping before `TECHNICAL_TEAM`)
     - `tech_headed_unit_ids` (own `TECHNICAL_DEPARTMENT` where `is_team_board=False`)
     - `team_admin_root_ids` & `team_admin_unit_ids` (every `TECHNICAL_TEAM` where user holds `role_type=ADMIN` directly on the team OR on a child unit with `is_team_board=True`, expanding to that team's ENTIRE subtree — **fixes SEC-C12**!)
     - `managed_project_ids` (open projects managed directly + direct child Parts of managed Programs)
     - `assigned_subsystem_ids`
     - `capabilities: frozenset[str]` (union of `role.capabilities` scoped per org unit!)
     - `ranking_governance` (`is_ranking_admin`, `is_ranking_config_admin`, `is_ranking_publish_admin` from Lane-2 `Membership`s + Superuser)
     - `team_ranking_unit_ids` (technical team subtrees where user holds `RoleCapability.RANKING_TEAM_ACCESS` — **ONLY Team Lead & assigned Team Manager!**)
     - `is_ranking_stealth_denied` (see Phase 3!).
3. **`backend/apps/members/services/group_sync_service.py` & `role_service.py` & `org_unit_service.py`:**
   - Update `GroupSyncService` to read `Role.capabilities` (`system.admin`) instead of hardcoded `BOARD_UNIT`/`ADMIN_ROLES`/`"treasurer"`.
   - Enforce `is_leadership=True` whenever `role_type in (ADMIN, HEAD_OF_DEPARTMENT)` in `RoleService` (**fixes SEC-M11**).
   - Lock `code` immutability on `is_system_seeded=True` `OrgUnit` and `Role` records (**fixes SEC-M11**).
   - Update `ProjectService.ensure_program_team_board()` (`projects/services/project_service.py`) to set `is_team_board=True` on the auto-created Team Board `OrgUnit` and attach `capabilities=["ranking.team_access"]` to **Team Lead** and `capabilities=["ranking.team_access", "ranking.team_publish", "meetings.decide_excuses"]` to optional **Team Manager**, while assigning `capabilities=[]` to all other Team Board roles!

### Risks & Safeguards
- **Risk:** Seeded `team-manager` (`imane-lounis`) loses Club System Admin rights over Club/ROV units.
- **Safeguard:** Handled explicitly in Phase 7 compatibility audit (confirming whether any existing user legitimately needs a separate Board/System Admin membership while keeping `team-manager` strictly FS-scoped).

### Acceptance Criteria
- Zero hardcoded role/unit slug checks remain in `members/access.py` and `group_sync_service.py`.
- Creating a new Program via Wizard automatically marks its Team Board `is_team_board=True`, grants `ranking.team_access` ONLY to Team Lead & optional Team Manager, and resolves all Team Board members uniformly to their team's full subtree.

---

## Phase 3 — Permission Inheritance, Multi-Membership Composition & Conflict Resolution

### Objectives
Encode deterministic precedence rules in `AccessContext`: deny-by-default, scope-partitioned union for multi-hatted users, Separation of Duties (SoD) explicit denials, account status gates (`ALUMNI`/`ON_LEAVE`), and the **Team Board Ranking Stealth Engine**.

### Prerequisites
- Phase 2 `AccessContext` operational.

### Affected Files & Exact Changes
1. **`backend/apps/members/authorization.py`:**
   - **Scope-Partitioned Union:** Implement `can(action, module, target_org_unit=None, target_project=None, target_subsystem=None, target_member=None, actor_is_initiator=False)` so capabilities held in Unit A NEVER bleed into Unit B.
   - **Account Status Enforcement:** `is_active=False` -> hard reject; `status=ALUMNI` -> read-only directory/docs/assistant + own alumni profile only; `status=ON_LEAVE` -> read-only self/directory, blocks operational writes/approvals/loans.
   - **Explicit SoD Denials (`assert_sod`):** Reusable guard verifying `actor.pk != initiator_id`, `actor.pk != target_member_id` (for certifications/loans/assessments/exclusions), and `not is_contributor` (for deliverable reviews, deadline relief, blocker impact validation).
   - **Team Board Ranking Stealth Predicate (`can_see_ranking_surface` / `is_ranking_stealth_denied`):**
     - `is_team_board_member = bool(team_admin_root_ids)`
     - `has_ranking_grant = is_superuser or ranking_governance.any or bool(team_ranking_unit_ids)`
     - **Explicit Stealth Rule:** If `is_team_board_member and not has_ranking_grant` -> **`is_ranking_stealth_denied = True`**. This **overrides** any secondary Regular Member or Dept Head role on Ranking/Scoring surfaces so a Group 4C Team Board member (e.g. Chief Engineer, Workshop Lead) can NEVER discover or access `/ranking/*`, `/scoring/*`, `/work/ranking-data`, `EmailTopic.RANKING`, `enter_quality`, `quality_mark`, `engagement/sheet` scores, or ranking notifications!
2. **`backend/apps/members/permissions.py`:**
   - Add `RankingStealthPermission(BasePermission)` that raises `NotFound()` (`404`) instead of `PermissionDenied()` (`403`) whenever `is_ranking_stealth_denied` or unauthorized for a stealth ranking/scoring endpoint.
3. **`backend/apps/members/serializers.py` (`MeSerializer` & `MemberPreferencesSerializer`):**
   - Emit structured `capabilities` matching every module & action (including `finance`, `bom`, `subsystems`, `projects`, `reporting`, `available_email_topics`).
   - When `ctx.is_ranking_stealth_denied`: **OMIT `capabilities.ranking`**, **OMIT `capabilities.scoring`**, **STRIP `"ranking"` from `available_email_topics` and `muted_email_topics`**, and reject `"ranking"` on `PATCH /api/auth/me/` as an unrecognized choice!
   - Lock `study_level` on `PATCH /api/auth/me/` when Charter Art. 13 preparatory restriction would be violated.

### Risks & Safeguards
- **Risk:** Dual-hatted user (e.g. Chief Engineer who also heads a department) loses `enter_quality` on deliverables if stealth overrides it.
- **Safeguard:** Explicitly documented and verified: per business rule, non-Lead/non-Manager Team Board members must not know ranking exists; quality grading of deliverables in that department is performed by Team Lead / Team Manager / Ranking Admin or designated non-Board evaluator.

### Acceptance Criteria
- Unit tests verify all 5 precedence rules across 15+ multi-membership combinations (Club Head + Tech Member, FS Team Board 4C + ROV Member, FS Team Board 4A + Club Member, Alumni, On-Leave, Self-Approval SoD).

---

## Phase 4 — Backend Authorization, Object-Level Scoping & API Hardening (All 20 Apps)

### Objectives
Refactor all 14 per-app access/permission modules to delegate to `AccessContext` and remediate every High, Medium, and Low vulnerability in [Security-Audit.md](file:///c:/Users/pc/enpracingteam/rbac_audit/Security-Audit.md).

### Prerequisites
- Phases 2 & 3 complete.

### Affected Files & Exact Changes (Grouped by Domain)
1. **Auth, Tokens, CSRF & Meta (`members/authentication.py`, `cookies.py`, `views.py`, `signals.py`, `config/views.py`, `config/settings.py`):**
   - Embed `tv` (`member.token_version`) in JWTs; verify `token["tv"] == user.token_version` in `CookieJWTAuthentication` (**fixes SEC-H01**).
   - Add `revoke_all_user_sessions(member)` (blacklists all `OutstandingToken`s, increments `token_version`, deletes Django `Session`s) called from `revoke_rights()`, `MemberManageView.delete()`, `discipline.workflow.confirm()`, and `Member.is_active` False transition.
   - Trigger `GroupSyncService` from `set_projects()`, `join_projects()`, `OrgUnit` save, and `ProjectMember` save/delete (**fixes SEC-H01**).
   - Bind `csrf_token` via HMAC to refresh/session JTI + `__Host-` prefix in HTTPS prod (**fixes SEC-M01**); set `samesite` in `clear_auth_cookies()`; document/check `NUM_PROXIES=1` (**fixes SEC-M02**); set `authentication_classes = []` on `HealthView`.
2. **Members & Org Management (`members/views.py`, `access.py`, `serializers.py`, `services/org_unit_service.py`):**
   - Expand `ContactAccess` and `MemberAdding` to include `team_admin_unit_ids` for Team Board (non-System-Admin members strictly inside own `TECHNICAL_TEAM` subtree) and `club_headed_unit_ids` (stopping before `TECHNICAL_TEAM` and stopping `MemberAdding.projects()` before Club ROOT!).
   - Allow Team Board (`team_admin_root_ids`) to create/edit team/project-scoped operational roles (`scope=TECHNICAL`, no `SYSTEM_ADMIN` / `RANKING` capabilities) for their own team.
   - Scrub ranking roles from `OrgUnitService.build_project_structure()` (**fixes SEC-M08**).
3. **Projects, Subsystems & BOM (`projects/*`, `subsystems/*`, `bom/*`):**
   - Route `ProjectSerializer` writes through `ProjectService`; make computed `progress` read-only; validate `department_ids` (**fixes SEC-M04**); allow Team Board to edit own team's Programs/Parts and create child Parts; expose `clone_blueprint` & `can_designate_pm` in `ProjectSerializer.get_permissions()`.
   - In `subsystems`: block PMs from altering `is_validation_step_override` or removing validation steps (**fixes SEC-H07**); unify legacy `PATCH .../steps/<step_id>/` into `LifecycleService.toggle_step_progress()` (**fixes SEC-M12**).
   - In `bom`: enforce parent-assembly + new-owner permission checks on `BomLineCreateView`/`BomLineDetailView`/`BomAssemblyDetailView` (**fixes SEC-H06**); restrict `owner_org_unit=None` deletes to BOM Managers; restrict global Rate Catalog (`project=None`) writes to `IsClubSystemAdmin` (**fixes SEC-M06**); enforce `actor != submitted_by` on `approve` & `status == APPROVED` on `generate-purchase-requests` (**fixes SEC-M05**); expose `can_contribute` + per-assembly `can_edit`/`can_add_line` + per-rate `can_edit`/`can_delete`; sanitize CSV export cells (**fixes SEC-H11**).
4. **Tasks & Work Management (`tasks/*`, `task_management/*`):**
   - In `tasks`: block `destroy` on `SUBMITTED`/`VALIDATED` tasks & freeze post-submit metadata (**fixes SEC-H13**); strip `quality_mark` for Group 4C; include `team_admin_unit_ids` for Team Board.
   - In `task_management` (Work): validate `department` belongs to `project` before `join_project()` (**fixes SEC-H05**); filter `GlobalActivityView`/`WorkOrderViewSet.activity` on `deliverable__proposal_status` and filter `BlockerViewSet`/`SearchView` on proposal visibility (**fixes SEC-H12**); require `heads(dependent_dept)` on dependencies & restrict `POST /blockers/` to involved users (**fixes SEC-H14**); enforce SoD on relief & blocker impact validation (**fixes SEC-M05**); restrict `Season.scoring_cutoff_at` writes to `is_scoring_config_admin` (**fixes SEC-M07**); **omit** `enter_quality`, `budget_tier`, `weight`, `allocated_points`, `rubric`, `scoring_cutoff_at` for Group 4C & Regular Members (**fixes SEC-C11**).
5. **Ranking & FCSS Scoring (`ranking/*`, `task_management/scoring_views.py`):**
   - Apply `RankingStealthPermission` (`404 Not Found`!) to ALL `/api/ranking/*`, `/api/contributions/*`, and `/api/scoring/*` endpoints for Group 4C (**fixes SEC-C11**).
   - Scope Team Lead (4A) & Team Manager (4B) Ranking strictly to `ctx.team_ranking_unit_ids` (never rival teams or Club!).
   - Strip head's private `assessment` on `/api/ranking/members/{self}/` (**fixes SEC-M08**).
   - Restrict `RunViewSet.rankings` to `ScoringAdmin` (**fixes SEC-M07**) and add `GET /api/scoring/runs/formula-options/` for `ScoringPublishOrAdmin`.
6. **Reporting, Discipline, Engagement & Meetings (`reporting/*`, `discipline/*`, `engagement/*`, `meetings/*`):**
   - `reporting`: scope Dashboard & Team Reports strictly by `SYS` / `TEAM` / `DEPT`; strip ranking/quality/presence-score columns for Group 4C; sanitize XLSX export cells (**fixes SEC-H11**).
   - `discipline`: add originating `org_unit`/`project` scope filtering on reports/warnings for shared members; hide `report` FK from warned member (**fixes SEC-H16**); fix Program PM rollup in `managed_member_ids()`.
   - `engagement`: omit `contributions.season_points` & `contributions.scores` on `/sheet/{id}/` for Group 4C (**fixes SEC-C11**); scope volunteering `participant_ids` & validation (**fixes SEC-H16**); validate `TrainingSessionField` visibility.
   - `meetings`: scope scheduling/running/presence strictly to `SYS` / `TEAM` / `DEPT` (never cross-team Councils!); restrict `excuse_reason`/`excuse_note` strictly to self & excuse deciders (`SYS` or owning team's Team Manager); block forging or mutating `MeetingKind.COUNCIL` (**fixes SEC-M09**); check permissions BEFORE `get_object_or_404` across all views (**fixes SEC-M09**).
7. **Purchasing, Inventory, Equipment, Finance, Documents, Communication & Assistant:**
   - `purchasing`: enforce SoD on Step-2 PR approval (`requester != final_approver`, **fixes SEC-H09**); cap `member_unit_ids` at direct units + assigned projects; mask PO prices for Regular Members; delegate Ops capabilities to `procurement.*`.
   - `inventory` & `equipment`: delegate to `inventory.manage`, `equipment.manage`, `equipment.certify`; enforce SoD (`approver != borrower` for loans, `certifier != target` for certifications — **fixes SEC-M05**).
   - `finance`: scope `FinanceAccess` strictly by `SYS` / `finance.manage_accounting` / `TEAM` / `DEPT`; add `has_object_permission()` on `/api/finance/plan/*` blocking Regular Members and isolating FS vs ROV blocks (**fixes SEC-C08**); replace manual expense hard-delete with audited void/reversal (`FinanceAuditLog`); add SSRF IP validation on `photo_url` (**fixes SEC-M10**).
   - `documents`: enforce `can_upload_to(org_unit, project, subsystem)` on `create` & `partial_update` (**fixes SEC-H08**); exclude `REJECTED` versions in `download()`; scope `LessonViewSet` reads/writes to visible units/teams.
   - `communication`: extend `FORBIDDEN_RANKING_TERMS` to `en`/`fr`/`ar`; enforce guard on BOTH in-app `Notification` creation and emails; block all ranking notifications for Group 4C; scope `breach_reported()` to incident's unit/project; stop putting Dept Heads in `CC:` (**fixes SEC-H15**).
   - `assistant`: add `visibility` + `org_unit` to `AssistantSource`; filter `answering.nearest()` by caller's `AccessContext` before vector search; add `AssistantAskThrottle` (`15/min`); harden `docx_text()` with `defusedxml` & size caps (**fixes SEC-H10**).

### Risks & Safeguards
- **Risk:** Breaking existing frontend calls that expect `403` vs `404` or renamed capability keys.
- **Safeguard:** Keep existing `MeSerializer.capabilities` keys backward-compatible while adding new explicit capability blocks; regenerate OpenAPI schema (`npm run api:sync`) alongside Phase 5.

### Acceptance Criteria
- Every single Critical & High finding (`SEC-C01`–`SEC-C12`, `SEC-H01`–`SEC-H16`) has a passing automated security regression test.
- `python manage.py spectacular --validate` passes with zero warnings.

---

## Phase 5 — Frontend Visibility, Navigation, Route Guards & UI Parity

### Objectives
Align all 25 Next.js feature modules, `<AppShell>`, `HomeDashboard`, and `90+` routes 1-to-1 with backend `AccessContext` capabilities, fix all 8 verified UI mismatches (`M-1`–`M-8`), and guarantee 100% Ranking stealth for Group 4C.

### Prerequisites
- Phase 4 backend APIs and regenerated OpenAPI TypeScript types (`frontend/src/lib/api/schema.d.ts`).

### Affected Files & Exact Changes
1. **`frontend/src/components/app-shell/app-shell.tsx`:**
   - Gate `ranking` (`/ranking`) on `Boolean(me.capabilities?.ranking?.can_access_monthly)` (**never rendered for Group 4C!**).
   - Gate `finance` (`/finance`) on `Boolean(me.capabilities?.finance?.can_view_any)` (hidden from Regular Members).
   - Mask `/ranking/*` AND `/work/ranking-data` header sections as `"home"` whenever unauthorized (matching `/scoring/*` at line 289).
2. **`frontend/src/features/home/home-dashboard.tsx`:**
   - Filter Quick Action Shortcuts dynamically by backend `capabilities` (removing hardcoded `/ranking` at line 157 and `/finance` at line 175 when unauthorized).
3. **Complete 12-Point Ranking Stealth Sweep for Group 4C:**
   - `frontend/src/features/profile/email-preference.tsx`: drive checkboxes dynamically from `me.available_email_topics` (never hardcoded `EMAIL_TOPICS` containing `"ranking"`!).
   - `frontend/src/features/workflow/workflow-header.tsx` & `hub/ranking-data-page.tsx`: gate `"Ranking data"` tab strictly on `me.capabilities?.ranking?.can_manage_quality_inputs`; filter dept dropdown to authorized depts; render `<NotFound />` (`404`) when unauthorized.
   - `frontend/src/features/ranking/*`: render `<NotFound />` (`404`) on ALL `/ranking/*` routes when `!me.capabilities?.ranking?.can_access_monthly`; fix infinite skeleton on `/ranking/team` (`team-ranking.tsx:37,82`).
   - `frontend/src/features/engagement/member-sheet.tsx:290-308`: hide `"Contributions & Ranking"` card whenever `contributions.scores` is absent/unauthorized.
   - `frontend/src/features/tasks/task-steps.tsx`, `features/work/task-board.tsx`: render `quality_mark` only when present in API payload.
   - `frontend/src/features/notifications/notification-item.tsx`: gracefully ignore/omit any ranking notification types for stealth users.
4. **Fix All Remaining Mismatches (`M-2` through `M-8`):**
   - `projects/project-view.tsx:456`: gate Clone Blueprint on `project.permissions.clone_blueprint`.
   - `projects/project-team-panel.tsx:46`: gate PM designation on `project.permissions.can_designate_pm`.
   - `bom/bom-workspace-page.tsx:508,639,831`: gate buttons per-assembly (`assembly.can_edit` / `assembly.can_add_line` / `bom.permissions.can_contribute`) so assigned G5 engineers can edit and G3 Dept Heads never see buttons on sibling depts!
   - `bom/rate-catalog-page.tsx:49-53,166,232` & `bom/bom-list-page.tsx:254`: gate Delete per row (`item.can_delete`), filter project pickers to managed projects, fix empty `projectId` default bug.
   - `scoring/runs.tsx:149` & `scoring/run-detail.tsx:208`: switch `StartRunForm` to `formula-options` endpoint; hide leaderboard/member links unless `scoring.admin`.
   - Add loading + capability guards to `/stock/new`, `/workshop/new`, `/discipline/report`, `/discipline/new`, `/tasks/new`, and `/finance/expenses/new`.
   - Gate Org Chart member links on `sheets.has(id)` (`org-chart.tsx`, `unit-page.tsx`, `project-department-view.tsx`); fix `FinanceTabs` (`finance-parts.tsx:35-41`); filter Subsystems Create dept picker (`subsystems-explorer.tsx:198`); add Visibility Scope selector to Assistant Sources upload (`sources-page.tsx`).

### Acceptance Criteria
- `npm.cmd run api:check`, `typecheck`, `lint` (0 errors), full Vitest suite, and `next build` pass cleanly.
- All 12 checks in the [Module-Visibility-Matrix.md §5 Ranking Invisibility Checklist](file:///c:/Users/pc/enpracingteam/rbac_audit/Module-Visibility-Matrix.md#L118-L133) pass for Chief Engineer & Manufacturing & Workshop Lead.

---

## Phase 6 — Database Changes & Safe Additive Migrations

### Objectives
Introduce only the **minimal, normalized, additive schema changes** required for zero-hardcoding RBAC, immediate token revocation, RAG corpus isolation, and financial auditability — with zero breaking column drops and full reverse-migration safety.

### Exact Additive Schema Plan

| App & Migration | Schema Change | Constraints / Indexes | Data Migration & Rollback Strategy |
|---|---|---|---|
| `members.0023_rbac_capabilities_and_token_version` | 1. `Role.capabilities = JSONField(default=list, blank=True)`<br>2. `OrgUnit.is_team_board = BooleanField(default=False)`<br>3. `Member.token_version = PositiveIntegerField(default=1)` | `Index(fields=["is_team_board"], name="idx_org_unit_is_team_board")`<br>`CheckConstraint(token_version__gte=1)` | **Forward data migration (idempotent):** backfill `is_team_board=True` on `fs-team-board` (and any existing Program Team Boards); backfill `Role.capabilities` on seeded roles (`president`/`vice-president`/`board-member`/`information-systems-lead` -> `["system.admin"]`; `team-lead` & Program Team Leads -> `["ranking.team_access"]`; `team-manager` & Program Team Managers -> `["ranking.team_access", "ranking.team_publish", "meetings.decide_excuses"]`; `treasurer` -> `["finance.manage_accounting", "finance.view_all", "governance.bureau_position"]`; `operations-lead` -> `["procurement.approve_operations", "procurement.fulfill", "sponsorship.manage", "inventory.manage", "equipment.manage"]`; `logistics-coordinator` -> `["procurement.fulfill", "inventory.manage", "equipment.manage", "sponsorship.manage"]`; `manufacturing-workshop-lead` -> `["equipment.certify", "equipment.manage", "inventory.manage"]`).<br>**Rollback:** Standard Django reverse migration drops the 3 new columns cleanly with zero loss of existing membership/project data. |
| `assistant.0002_source_visibility_scope` | 1. `AssistantSource.visibility = CharField(choices=SourceVisibility, default="public")`<br>2. `AssistantSource.org_unit = ForeignKey("members.OrgUnit", null=True, blank=True, on_delete=SET_NULL)` | `Index(fields=["visibility", "org_unit"])` | **Forward:** Existing sources default to `"public"` (or `"leaders"` if flagged during review).<br>**Rollback:** Reverse drops both nullable/defaulted fields. |
| `finance.0007_expense_void_and_audit` | 1. `Expense.is_voided = BooleanField(default=False)`, `voided_at`, `voided_by`, `void_reason`<br>2. `FinanceAuditLog` (immutable append-only table: `actor`, `action`, `entity_type`, `entity_id`, `before_json`, `after_json`, `reason`, `created_at`) | `Index(fields=["entity_type", "entity_id", "-created_at"])` | **Forward:** Existing expenses have `is_voided=False`; zero data touched.<br>**Rollback:** Drop new columns & `FinanceAuditLog`. |
| `discipline.0003_incident_scope_unit` | 1. `BreachReport.org_unit` & `project` (nullable FKs)<br>2. `MemberWarning.org_unit` & `project` (nullable FKs) | `Index(fields=["org_unit", "project"])` | **Forward:** Existing historical rows remain readable by System Admins & issuing actor (nullable FKs, zero breakage).<br>**Rollback:** Drop nullable FKs. |

### Safeguards
- Test both forward (`migrate`) and reverse (`migrate <app> <prev>`) + `seed_all --verify` on a clean local Postgres snapshot before touching production data.
- Never alter or copy legacy migrations; all migrations branch strictly from Project A's current heads.

---

## Phase 7 — Existing-User Compatibility & Live Seeded Data Cutover

### Objectives
Ensure every existing member in the live/seeded ENP Racing Team database transitions smoothly with **zero accidental lockout** and **zero lingering privilege leakage**.

### Seeded / Production Persona Compatibility Audit

| Live / Seeded Member Example | Current Effective Access | Target Post-Cutover Access | Compatibility Action Required |
|---|---|---|---|
| **Club President / VP / Board Members / `information-systems-lead` (Mohamed Amine Ould Khaoua)** | Group 1 System Admin (`Admins`, `is_staff=True`) | **Group 1 System Admin** (`RoleCapability.SYSTEM_ADMIN`, `Admins`, `is_staff=True`) | Backfilled automatically by `members.0023`. Verify non-superuser admins respect SoD & Policy D-3 (cannot self-assign ranking roles). |
| **Formula Student Team Manager (`imane-lounis` @ `fs-team-board`)** | **BROKEN:** Currently Club System Admin globally (`Admins`, `is_staff=True`)! | **Group 4B Team Board — Team Manager** (full FS team admin + FS Team Ranking + FS excuse decisions; `is_staff=False`; **NO** Club/ROV admin!) | **Explicit Product Confirmation before cutover:** Confirm whether `imane-lounis` should be strictly FS Team Manager (Group 4B) or ALSO hold a separate Club Board membership. Run `GroupSyncService.sync_all_members(sync_staff=True)` so her stale `Admins` group & `is_staff` are cleanly revoked! |
| **Formula Student Team Lead (`zahreddine-sebaa` @ `fs-team-board`, Program PM)** | Under-privileged on FS depts in `task_management`/`purchasing`; leaked into `executive-bureau` ranking & `is_staff=True` | **Group 4A Team Board — Team Lead** (full FS subtree admin + Program/Part PM + **FS Team Ranking**; `is_staff=False`) | Backfilled with `ranking.team_access`; gains uniform FS subtree operational admin across all 20 modules. |
| **Formula Student Chief Engineer (`aimen-hocine-hamour` @ `fs-team-board`)** | Under-privileged on FS tasks/WOs/members; **LEAKED Ranking, `/api/docs/`, `/admin/`, Board docs & budgets!** | **Group 4C Team Board — Other** (full FS subtree operational admin identical to Team Lead/Manager + **100% `404` Ranking Stealth** + `is_staff=False`) | Gains full FS operational admin while ALL ranking/scoring UI & APIs vanish completely! |
| **Manufacturing & Workshop Lead (`youcef-bengoumida` @ `fs-team-board` & `dept-projet`)** | Dual-hatted! Hardcoded global Workshop/Stock + `dept-projet` Head (spanning ROV!) + **LEAKED Ranking!** | **Group 4C (FS Team Board) + Group 6C (`equipment.certify`, `equipment.manage`, `inventory.manage`)** + if still `dept-projet` Head, strictly Club-scoped (`club_descendant_ids` excludes ROV!) + **100% `404` Ranking Stealth**! | Verify dual-role compatibility: retains full Workshop safety certification + FS Team Board admin, loses unintended MATE ROV write leak and ALL ranking visibility! |
| **Treasurer (`executive-bureau`)** | Full Finance + leaked Meetings/Docs/Ranking/Admin (`is_staff=True`) | **Group 6A Treasurer** (`finance.manage_accounting`, `finance.view_all`, `governance.bureau_position`; `is_staff=False`) | Retains 100% of Finance Accounting + Budget Plan + Sponsor Read; loses unintended cross-club leaks. |
| **Operations Lead (`hammouda-baouchi`) & Logistics Coordinators (`dept-operations`)** | Full Purchasing/Stock/Equipment/Sponsors (+ self-approval bug) | **Group 2 + Group 6B-1 (Operations Lead)** & **Group 5 + Group 6B-2 (Logistics Coordinator)** with SoD | Retains full operational fulfillment; Step-2 PR self-approval gated by Treasurer/System Admin co-sign. |
| **Club & Technical Dept Heads (5 FS Leads, Media, Business, Training)** | Own dept + leaked `is_staff=True`, `executive-bureau`, `/finance/plan/*` ROV deletes | **Group 2 / Group 3** strictly scoped to own department (`is_staff=False`) | Zero workflow loss inside own department; cross-team leaks eliminated. |
| **MATE ROV Team & Regular Members** | Protected partially in `subsystems`/`bom`, exposed in `finance/plan`, `documents`, `work`, `tasks` | **Group 4 (ROV Team Board)** + **Group 5 (Regular Members)** fully isolated from FS & Club | Complete SEC-03 isolation between Formula Student and MATE ROV. |

### Cutover Procedure
1. Run `python manage.py migrate` (Phase 6 additive migrations + capability backfill).
2. Run `python manage.py sync_groups` (idempotent `GroupSyncService.sync_all_members(sync_staff=True)`).
3. Run a read-only audit command `python manage.py audit_rbac_snapshot` printing every member's resolved group, `is_staff`, capabilities, and ranking visibility before/after cutover to verify zero anomalies.
4. Update `seed_org_units.py`, `seed_roles.py`, and `seed_all.py` to match the new dynamic flags and verify `python manage.py seed_all --verify`.

---

## Phase 8 — Security, Stealth, Revocation & Regression Testing

### Objectives
Prove empirically — via automated tests across backend and frontend — that every security boundary, stealth rule, SoD rule, immediate revocation guarantee, and existing workflow works with zero regressions.

### Required New Test Suites

1. **Backend Security & Privilege Escalation Suite (`backend/apps/members/tests/test_rbac_security.py`):**
   - `ProjectMember.role_ref` escalation attempts (`ranking-admin`, `Department Heads`) by PM & Team Board -> `400`/`403`.
   - `give_manager_role()` on FS Part PM -> asserts zero `dept-projet` membership created & `403` on MATE ROV.
   - `executive-bureau-member` isolation across Finance, Documents, Meetings, Ranking, Purchasing, Notifications.
   - `team-manager` isolation -> asserts `is_club_system_admin == False`, `is_staff == False`, `403` on `/admin/`, `/api/roles/`, `/api/projects/wizard/`, and MATE ROV writes.
   - Non-superuser System Admin vs Superuser protection across `/api/members/<pk>/manage/`, `/api/memberships/`, and `/api/discipline/exclusions/` (including 2-person exclusion rule!).
   - Immediate revocation tests: deactivating/demoting a member or ending a membership immediately returns `401`/`403` on the very next request with the **same existing access cookie** (testing `token_version` & `OutstandingToken` blacklisting!).
2. **Backend Team Board Ranking Stealth Suite (`backend/apps/ranking/tests/test_team_board_stealth.py`):**
   - Parameterized matrix testing **Team Lead (4A)**, **Team Manager (4B)**, **Chief Engineer (4C)**, **Manufacturing & Workshop Lead (4C)**, **Custom Team Board Role (4C)**, **Dual-Hatted 4C + Regular Member**, and **Dual-Hatted 4C + Tech Dept Head**:
   - Asserts **EVERY** Group 4C persona receives **`404 Not Found`** (never `200`, never `403`!) on ALL `/api/ranking/*`, `/api/contributions/*`, and all 21 `/api/scoring/*` endpoints.
   - Asserts `/api/auth/me/`, `/api/work/me/`, `/api/work/deliverables/{id}/`, `/api/work/work-orders/{id}/`, `/api/engagement/sheet/{id}/`, `/api/reporting/*`, `/api/roles/`, `/api/memberships/`, `/api/members/{id}/manage/`, `/api/org-units/{id}/structure/` contain **ZERO** occurrences of ranking/scoring keys, `"ranking"` email topic, `enter_quality`, `scoring_cutoff_at`, `quality_mark`, or ranking role codes for Group 4C!
   - Asserts Group 4A & 4B access ranking strictly for their own `TECHNICAL_TEAM` and get `404`/`403` on rival teams (FS <-> MATE ROV) and Club departments!
3. **Backend Cross-Team & Object-Level Isolation Suite (`test_cross_team_isolation.py`):**
   - FS <-> MATE ROV isolation across `projects`, `subsystems`, `bom`, `bom/rate-catalog`, `finance/plan`, `tasks`, `task_management` (`join_project`, dependencies, blockers, activity/search proposals), `documents` (folder upload + rejected version download), `meetings` (Councils + private excuse notes), `discipline`, `engagement`, and `assistant` (visibility-scoped RAG).
   - Separation of Duties tests for Purchasing Step 1+2, BOM approval + approved-only PR generation, Equipment loans & safety certifications, Deliverable reviews & relief/blocker impact, and CSV/XLSX formula sanitization.
4. **Frontend Visibility & Stealth Verification (`frontend/src/features/**/__tests__/`):**
   - Vitest component tests for `<AppShell>`, `<HomeDashboard>`, `<EmailPreferences>`, `<WorkflowHeader>`, `<MemberSheet>`, `<BomWorkspace>`, `<RateCatalogPage>`, `<ProjectView>`, `<ScoringRuns>`, and all guarded create pages across mocked `Me` payloads for Groups 1, 2, 3, 4A, 4B, 4C, 5, and 6A–6E.
   - Dedicated Group 4C DOM snapshot test asserting the 12-point Ranking Invisibility Checklist.

### Final Verification Commands (Executed Only After User Approval & Implementation)
```powershell
# Backend full verification
backend\.venv\Scripts\python.exe backend\manage.py check --deploy
backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check --dry-run
backend\.venv\Scripts\python.exe backend\manage.py seed_all --verify
backend\.venv\Scripts\python.exe backend\manage.py test

# Frontend & API contract verification
Set-Location frontend
npm.cmd run api:check
npm.cmd run typecheck
npm.cmd run lint
npx.cmd vitest run
npm.cmd run build
```

---

## Open Architectural Decisions Requiring Your Approval Before Implementation

Before proceeding to Phase 1, please review and confirm **3 explicit policy choices**:

1. **Formula Student `team-manager` (`imane-lounis`):** Confirm that `team-manager` should be strictly **Group 4B (FS Team Board Admin + FS Team Ranking + FS Excuses, NOT Club System Admin)** — and if Imane Lounis also needs club-wide System Admin authority, she should hold an explicit Board / Club Admin membership rather than hardcoding `team-manager` into `ADMIN_ROLES`.
2. **Legacy Monthly Ranking (`/ranking/*`) for Regular Members (Group 5) & Department Heads (Groups 2/3):**
   - **Option A (Recommended):** Keep `/ranking` strictly **hidden (`404` stealth) for Group 4C (Other Team Board Members)** and keep Group 4A (Team Lead) + Group 4B (Team Manager) team-scoped, while preserving Regular Members' own self-view (`/ranking/me` with head's private `note` stripped) and Dept Heads' own-dept view (excluding `executive-bureau`).
   - **Option B (Strict Confidentiality Club-Wide):** Hide ALL ranking & scoring surfaces (`404` stealth) from **everyone** except Superusers, Group 6E Ranking Governance roles, Team Lead (4A), and Assigned Team Manager (4B) (so neither Regular Members nor non-Lead/non-Manager Board members see any ranking UI).
3. **`is_staff = False` for Non-System-Admins:** Confirm removing Django Admin (`/admin/`) and `/api/docs/` access from Club Dept Heads, Tech Dept Heads, Team Board Members, and Treasurer so only **System Administrators** hold `is_staff = True` (preventing `/api/schema/` and `/admin/` leaks of confidential ranking & cross-team models).
