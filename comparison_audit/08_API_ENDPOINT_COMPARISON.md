# 08 — API Endpoint Comparison (Project A vs Project B)

> **Scope:** Complete comparison of every REST API route across Project A (`backend/config/urls.py` → 17 mounted apps, **239 OpenAPI paths**) and Project B (`ENPRacingTeam101/backend/config/urls.py` → 8 mounted apps, **168 URL patterns / ~245 HTTP operations**).

---

## 1. Root URL Mounting & Critical Namespace Collisions

| Prefix / Root Route | Project A (`backend/config/urls.py:24-48`) | Project B (`ENPRacingTeam101/backend/config/urls.py:25-46`) | Collision / Divergence Impact |
|---|---|---|---|
| `/admin/` | Django Admin (hardened) | Django Admin (unhardened) | Same path; incompatible security posture |
| `/api/health/` | `config.views.health` (`AllowAny`) | `config.views.health` (`AllowAny`) | Identical (`200 {"status":"ok","database":"ok"}`) |
| `/api/schema/`, `/api/docs/` | `drf-spectacular` OpenAPI JSON + local Swagger UI (`IsAdminUser`) | **Missing** | Frontend A's `npm run api:types` / `api:check` requires `/api/schema/` |
| `/media/<path>` | **Not mounted** (all files API-gated) | Mounted via `django.views.static.serve` (`SERVE_MEDIA=True` default) | Security divergence (unauthenticated media serving in B) |
| `/api/` | `members`, `projects`, `subsystems`, `tasks`, `communication`, `purchasing`, `inventory`, `finance`, `meetings`, `reporting`, `documents`, `equipment`, `ranking`, `discipline`, `engagement`, `assistant` | `members`, `projects`, `communication` | **CRITICAL COLLISION #1:** `/api/finance/summary/` exists in both A & B with completely different payloads & RBAC! |
| `/api/subsystems/` | Mounted under `/api/` (`subsystems/`, `lifecycle-steps/`) | Mounted under `/api/subsystems/` (`lifecycle-steps/` moves to `/api/subsystems/lifecycle-steps/`) | URL prefix shift breaks Frontend A's `/api/lifecycle-steps/` & `/api/subsystems/<id>/steps/<step_id>/` |
| `/api/work/` vs `/api/task/` | `/api/work/` (`apps.task_management.urls`) | `/api/task/` (`apps.task_management.urls`) | Complete URL prefix + sub-route divergence |
| `/api/scoring/` vs `/api/ranking/` | `/api/scoring/` (`task_management.urls_scoring`) AND `/api/ranking/` (`apps.ranking.urls`) | `/api/ranking/` (`task_management.urls_ranking`) | **CRITICAL COLLISION #2:** `/api/ranking/` is transparent monthly club ranking in A vs confidential 404-hidden FCSS scoring in B! |
| `/api/bom/` | **Missing** | `/api/bom/` (`apps.bom.urls` — 22 URL patterns) | Clean addition from B (zero conflict with A) |
| `/api/finance/` | Mounted via `/api/` (`finance/summary/`, `finance/budgets/`, `finance/expenses/`, `finance/sponsorships/`) | Mounted at `/api/finance/` (`summary/`, `blocks/`, `items/`) | **CRITICAL COLLISION #1:** `/api/finance/summary/` collides; sub-paths (`budgets`/`expenses`/`sponsorships` vs `blocks`/`items`) are disjoint |

---

## 2. Shared-Module Endpoint-by-Endpoint Comparison

### 2.1 Auth, Members, Org Units, Roles & Memberships (`apps.members`)

| Method | Project A URL | Project B URL | Auth & Permissions (A / B) | Schema, Behavior & Compatibility Differences |
|---|---|---|---|---|
| `POST` | `/api/auth/otp/request/` | `/api/auth/otp/request/` | `AllowAny` / `AllowAny` | Both accept `{email}` → `200`/`429`. **A** hashes email before lookup (no enumeration) + uses `NUM_PROXIES`; **B** checks cooldown after lookup (enumerable) + trusts raw `X-Forwarded-For`. |
| `POST` | `/api/auth/otp/verify/` | `/api/auth/otp/verify/` | `AllowAny` / `AllowAny` | Both `{email, code}` → `200` + cookies (`access_token`, `refresh_token`, `csrf_token`). **A** calls `update_last_login`; **B** omits it. |
| `POST` | `/api/auth/refresh/` | `/api/auth/refresh/` | `AllowAny` / `AllowAny` *(both omit CSRF header check)* | **A** catches deleted/inactive user cleanly (`401` + clear cookies); **B** raises unhandled `500` on deleted/inactive member. |
| `POST` | `/api/auth/logout/` | `/api/auth/logout/` | `AllowAny` / `AllowAny` *(both omit CSRF header check)* | Identical blacklist + cookie clearing. |
| `POST` | *(disabled — 404)* | `/api/auth/login/` | — / `AllowAny` | **B-only:** `TokenObtainPairView` returning raw `{access, refresh}` JSON (bypasses passwordless OTP & HttpOnly cookies). |
| `GET` | `/api/auth/me/` | `/api/auth/me/` | `IsAuthenticated` / `IsAuthenticated` | **Incompatible payloads:** A returns `language`, `muted_email_topics`, `study_level`, `study_field`, `race_number`, `skill`, `projects: [{id, name, category, manages}]`. B returns `number`, `academic_year`, `skills[]`, `history`, `subsystems`, `is_staff`, `is_superuser`, `projects: [{project_id, project_name, ...}]`, and precomputed `capabilities` (w/ masked `ranking` dict). |
| `PATCH` | `/api/auth/me/` | *(405 Method Not Allowed)* | `IsAuthenticated` / — | **A-only:** Updates `language`, `study_level`, `study_field`, `race_number`, `muted_email_topics`. |
| `GET`/`PATCH` | `/api/auth/me/alumni/` | *(404)* | `IsAlumni` / — | **A-only:** Alumni self-service profile edit. |
| `GET` | `/api/org-units/` *(paginated)* | `/api/org-units/` *(unpaginated!)* | `IsAuthenticated` / `IsAuthenticated` | **Pagination break:** A returns `{count, next, previous, results}`; B sets `pagination_class=None` (bare array) and supports `?tree=true`, `?type=`, `?parent=`, `?is_active=`, `?search=`, `member_count`, `head_member`, `short_name`. |
| `POST` | *(405)* | `/api/org-units/` | — / `IsSystemAdmin` | **B-only:** Create `OrgUnit` via `OrgUnitService`. |
| `GET`/`PATCH`/`PUT` | *(404)* | `/api/org-units/<id_or_code>/` | — / GET: Auth; Write: `IsSystemAdmin` | **B-only:** OrgUnit detail & update by ID or code slug. |
| `GET` | *(404)* | `/api/org-units/<id_or_code>/members/` | — / `IsAuthenticated` | **B-only:** Unit + descendant members (`?level=`, `?status=`). Unmasked contacts. |
| `GET`/`POST` | *(404)* | `/api/roles/` | — / GET: Auth; POST: `IsSystemAdmin` | **B-only:** Catalog + project roles CRUD (masks ranking roles for non-ranking callers). |
| `GET`/`PATCH`/`PUT`/`DELETE` | *(404)* | `/api/roles/<id>/` | — / GET: Auth; Write: `IsSystemAdmin` | **B-only:** Role detail/update/safe-delete. |
| `GET` | *(404)* | `/api/permission-groups/` | — / `IsSystemAdmin` | **B-only:** Read-only catalog of 7 fixed Django `auth.Group`s. |
| `GET`/`POST` | *(404)* | `/api/memberships/` | — / GET: Auth; POST: `IsSystemAdmin` | **B-only:** Standalone paginated memberships CRUD (`?member=&org_unit=&role=&is_active=&is_primary=`, `replace_primary`, masks other users' ranking memberships). |
| `GET`/`PATCH`/`PUT`/`DELETE` | *(404)* | `/api/memberships/<id>/` | — / GET: Auth; Write: `IsSystemAdmin` | **B-only:** Update (**bug:** allows `member_id` change) & soft-end (`DELETE` → `204`). |
| `GET` | `/api/members/` *(no filters, `is_active=True`, contacts masked)* | `/api/members/` *(rich filters, unmasked contacts, no `is_active` filter)* | `IsAuthenticated` / `IsAuthenticated` | **A** masks `phone`/`facebook_url`/`linkedin_url` via `ContactAccess` and includes `projects` & `alumni_profile`. **B** adds `?status=&org_unit=&department=&level=&subsystem=&search=&ordering=` and masks ranking memberships. |
| `POST` | `/api/members/` | `/api/members/` | `IsClubAdmin` / `IsSystemAdmin` | **A** creates bare passwordless `Member`; **B** uses `MemberService.invite()` (optional `send_invite_email`). |
| `GET`/`POST` | `/api/members/add/` | *(404)* | `IsAuthenticated` / `MemberAdding.can_add` | **A-only:** Delegated web onboarding for Admins & Dept Heads (member + primary membership + charter Art.13/14 + position + projects + translated welcome email). |
| `GET` | `/api/members/<int:pk>/` | `/api/members/<id_or_code>/` | `IsAuthenticated` / `IsAuthenticated` | **A** masks contacts; **B** accepts slug, embeds `history` & `subsystems`, exposes contacts unmasked. |
| `GET`/`PATCH`/`DELETE` | `/api/members/<int:pk>/manage/` | `PATCH/PUT /api/members/<pk>/` & `/update/` | `MemberAdding.can_edit` (DELETE: `IsClubAdmin`) / `IsSystemAdmin` | **A** delegates non-leadership edits to Dept Heads + supports safe hard/soft `DELETE`. **B** is admin-only, no `DELETE`. **BOTH have superuser email-change takeover vulnerability!** |
| `POST` | `/api/members/<pk>/manage/memberships/` & `.../<mpk>/end/` | *(see `/api/memberships/`)* | `MemberAdding` | **A-only nested path:** Enforces Charter Art. 13/14, reopens same-day ended rows, auto-promotes next primary. |
| `GET` | `/api/executive-bureau/` | `/api/executive-bureau/` | `IsAuthenticated` / `IsAuthenticated` | Both unpaginated; A masks contacts, B does not. |

### 2.2 Communication & Notifications (`apps.communication`)

| Method | Project A URL | Project B URL | Differences |
|---|---|---|---|
| `GET` | `/api/notifications/` (`?unread=true`) | `/api/notifications/` (`?is_read=false&entity_type=`) | **A** returns structured i18n `{id, kind, actor, message, data, target, is_read, created_at}` (45 kinds). **B** returns flat `{id, message, is_read, related_entity_type, related_entity_id, created_at}`. |
| `GET` | `/api/notifications/unread-count/` | *(404)* | **A-only:** Returns `{"count": N}` (called globally by Frontend A `AppShell`). |
| `POST` | `/api/notifications/<id>/read/` | `/api/notifications/<id>/mark-read/` | URL name mismatch (`read` vs `mark-read`). |
| `POST` | `/api/notifications/read-all/` | `/api/notifications/mark-all-read/` | URL + response key mismatch (`{"count": N}` vs `{"marked_count": N}`). |
| `GET`/`POST` | *(N/A)* | `/api/task/notifications/` (`mark-read`, `mark-all-read`) | **B-only duplicate:** Task-entity-filtered copy of `/api/notifications/`. |

### 2.3 Projects (`apps.projects`)

| Method | Project A URL | Project B URL | Differences |
|---|---|---|---|
| `GET`/`POST` | `/api/projects/` | `/api/projects/` | **A** filters `?status=&category=&mine=`, allows Unit Leaders to create, annotates `health`, `tasks_*`, `permissions`, `key`. **B** filters `?season=&category=&project_kind=&parent_project=&status=&search=&ordering=`, `POST` is `IsSystemAdmin` only, includes `sub_projects`, `subsystems_progress_pct`, `participating_departments`, `team`. |
| `GET` | `/api/projects/creating/` | *(404)* | **A-only:** Returns `{can_create, unit_ids, can_name_manager}`. |
| `GET`/`PATCH` | `/api/projects/<pk>/` | `/api/projects/<pk>/` (+ `PUT`, `DELETE`) | **B** adds safe `DELETE` (`IsSystemAdmin`, returns `blocking_relations` on `400`). |
| `GET` | *(uses `/api/subsystems/?project=`)* | `/api/projects/<pk>/subsystems/` | **B-only:** Rolls up child `sub_projects` for `technical_program`, supports `?view=tree`. |
| `GET`/`POST`/`PATCH`/`PUT`/`DELETE` | *(404)* | `/api/projects/<pk>/members/` & `.../<pm_id>/` | **B-only:** Full scoped `ProjectMember` CRUD + atomic PM swap (`replace_project_manager`). |
| `GET`/`POST`/`PATCH`/`DELETE` | *(404)* | `/api/projects/wizard/{bootstrap,drafts,drafts/<uuid>,steps/<k>,check-emails,validate,commit}/` (7 routes) | **B-only:** Complete resumable Dual-Path Project Creation Wizard (`IsSystemAdmin` / `IsDraftOwnerOrSuperuser`). |

### 2.4 Subsystems (`apps.subsystems`)

| Method | Project A URL | Project B URL | Differences |
|---|---|---|---|
| `GET` | `/api/lifecycle-steps/` | `/api/subsystems/lifecycle-steps/` (+ `POST`, `<pk>/` `GET/PATCH/DELETE`) | URL path changed; B adds full admin CRUD + `?subsystem=` / `?project=` filtering. |
| `GET` | `/api/subsystems/` (`?project=&org_unit=`) | `/api/subsystems/` (`?project=&org_unit=&status=&parent=&member=&exclude_complete=&search=&ordering=`) | **A** embeds inline `steps`, `members`, `permissions` on list. **B** uses lightweight `SubsystemListSerializer` and adds `POST /api/subsystems/` (`IsSubsystemManager`). |
| `GET`/`PATCH` | `/api/subsystems/<pk>/` (`PATCH {status}`) | `/api/subsystems/<pk>/` (+ `DELETE`, `PATCH` rejects `status`) | **B** moves status to `POST /api/subsystems/<pk>/status/` + `GET .../status-history/` and adds safe `DELETE` + `GET .../overview/`. |
| `PATCH` vs `POST` | `PATCH /api/subsystems/<pk>/steps/<step_id>/` | `POST /api/subsystems/<pk>/steps/<step_id>/toggle/` | Method & path mismatch; B also adds `GET/PUT /api/subsystems/<pk>/steps/` and `POST /api/subsystems/<pk>/steps/custom/`. |
| `GET`/`POST`/`PATCH`/`DELETE` | *(404)* | `/api/subsystems/{tree,my-subsystems,clone-blueprint,<pk>/members,assignments/<pk>,assignments/<pk>/transition,members/<mid>/history}/` | **B-only (10 routes):** Hierarchy tree, personal dashboard, cross-project cloning, engineer assignments, atomic transitions, historical status-at-end timeline. |

### 2.5 Finance (`apps.finance`) — **ROUTE COLLISION**

| Method | Project A URL | Project B URL | Differences |
|---|---|---|---|
| `GET` | **`/api/finance/summary/`** (`?year=`) | **`/api/finance/summary/`** | **DIRECT COLLISION:** A returns `{can_manage_budgets, can_manage_sponsors, can_see_all, budgets_count, over_budget_count, to_impute_count}` (scoped RBAC). B returns `{fs_total, rov_total, grand_total, secured_amount, remaining, secured_ratio, blocks[], by_status, by_priority, by_project}` (open to all authenticated members). |
| `GET`/`POST`/`PATCH`/`DELETE` | `/api/finance/budgets/*`, `/api/finance/expenses/*` (`+/{id}/invoice/`), `/api/finance/sponsorships/*` (`+/summary/`) — **16 ops** | *(404 — models exist in DB/Admin only)* | **A-only accounting APIs.** |
| `GET`/`POST`/`PATCH`/`PUT`/`DELETE` | *(404)* | `/api/finance/blocks/`, `/api/finance/blocks/<code>/`, `/api/finance/items/`, `/api/finance/items/<pk>/`, `/api/finance/items/<pk>/photo/` — **11 ops** | **B-only procurement budget planner APIs.** |

### 2.6 Task Management & FCSS Scoring (`apps.task_management`) — **PREFIX & CONTRACT DIVERGENCE**

- **Operational Prefix:** Project A uses **`/api/work/`** (~53 operations); Project B uses **`/api/task/`** (~85 operations).
- **Scoring/Ranking Prefix:** Project A uses **`/api/scoring/`** (16 operations, Club Admins only); Project B uses **`/api/ranking/`** (16 operations, 3-tier Ranking Admins + Dept Heads on quality inputs — **colliding with Project A's `/api/ranking/` monthly club ranking app!**).

| Functional Area | Project A Path (`/api/work/` or `/api/scoring/`) | Project B Path (`/api/task/` or `/api/ranking/`) | Exact Structural & Behavioral Delta |
|---|---|---|---|
| Capabilities | `GET /api/work/me/` | *(on `GET /api/auth/me/` `capabilities`)* | B has no `/api/task/me/` |
| Seasons | `GET/POST /seasons/`, `GET/PATCH/PUT /seasons/<id>/`, `GET /seasons/<id>/overview/` | `GET/POST /seasons/`, `GET/PATCH /seasons/<id>/`, `GET /seasons/<id>/overview/` | A unpaginated; B paginated (`IsSystemAdmin`) |
| Projects setup | `GET /projects/`, `GET /projects/<id>/`, `POST /projects/<id>/setup/` | `GET /projects/`, `GET /projects/<id>/overview/`, `POST/DELETE /projects/<id>/departments/(<ou>/)` | A replaces departments & season atomically; B adds/removes one department at a time |
| Work Orders | `GET/POST /work-orders/` (`?proposal=1`, `submit=false`), `POST .../submit-proposal/`, `approve/`, `reject/`, `to-planning/`, `activate/`, `cancel/`, `rubric/`, `weights/`, `GET .../activity/`, `dependencies/` | `GET/POST /work-orders/`, `POST /work-orders/propose/`, `approve-proposal/`, `reject-proposal/`, `plan/`, `activate/`, **`complete/`**, `cancel/`, **`GET .../history/`**, `activity/`, `budget-suggestion/` (stateless!) | B adds explicit `complete/` & `history/`; A adds `submit-proposal/`, persisted `rubric/`, batch `weights/`, WO-level `dependencies/`, child-inclusive `activity/` |
| Deliverables | `GET/POST /deliverables/`, `GET/PATCH /deliverables/<id>/` (embeds everything!), `submit-proposal/`, `approve/`, `reject/`, `mark-ready/`, `start/`, `cancel/`, `reopen/`, `progress/`, `assign/`, `milestones/`, `submit/`, `relief/`, `GET .../activity/`, `progress-log/` | `GET /deliverables/`, `GET/POST /work-orders/<wo>/deliverables/`, `POST .../propose/`, `GET/PATCH /deliverables/<id>/`, `approve-proposal/`, `reject-proposal/`, `mark-ready/`, `start/`, **`resume/`**, `update-weight/`, `update-progress/`, `cancel/`, `reopen/`, `GET .../history/`, `progress-log/` | A embeds submissions/deps/blockers/relief in detail; B splits them into dedicated list endpoints, adds `resume/` and single-deliverable `update-weight/` |
| Milestones | `POST /deliverables/<id>/milestones/`, `GET/PATCH/DELETE /milestones/<id>/`, `POST .../complete/`, `cancel/`, `GET .../history/` | `GET/POST /deliverables/<id>/milestones/`, `GET/PATCH/DELETE /milestones/<id>/`, `POST .../toggle-complete/`, `cancel/` | B embeds `history` in milestone detail; A has separate `/history/` |
| Assignments | `POST /deliverables/<id>/assign/`, `POST /assignments/<id>/unassign/`, `POST /assignments/<id>/role/` | `GET/POST /deliverables/<id>/assignments/`, **`GET .../assignments/history/`**, `DELETE /assignments/<id>/` | B adds `GET .../assignments/history/` and merges role change into `POST .../assignments/` |
| Dependencies | `GET/POST /dependencies/`, `GET /dependencies/<id>/`, `POST .../cancel/`, `manual-release/`, `GET/POST /dependency-proposals/`, `POST .../approve/`, `reject/` | `GET/POST /deliverables/<id>/dependencies/`, `POST .../dependencies/propose/`, `POST /dependency-proposals/<id>/{approve,reject}/`, `DELETE /dependencies/<id>/`, `POST .../manual-release/`, **`GET .../manual-release-audit/`** | B adds `manual-release-audit/` and `add/remove/change` proposal actions; A has flat `/dependencies/` list |
| Relief | `POST /deliverables/<id>/relief/` (dep OR blocker), `POST /relief/<id>/decide/` (approve OR reject) | `GET/POST /dependencies/<dep_id>/relief-intervals/` (Head-only), `POST /relief-intervals/<id>/approve/` (no reject) | Completely different paths, actors, and scope |
| Blockers | `GET/POST /blockers/`, `GET/PATCH /blockers/<id>/`, `POST .../resolve/`, `cancel/`, `validate-impact/` | `GET/POST /blockers/`, `GET/PATCH /blockers/<id>/`, **`POST/DELETE .../involvement/(<mid>/)`**, `POST .../resolve/`, `cancel/`, `validate/` | B adds standalone `involvement/` CRUD and returns `BlockerResolution` |
| Submissions & Reviews | `POST /deliverables/<id>/submit/`, `POST /submissions/<id>/review/` | `GET/POST /deliverables/<id>/submissions/`, `GET/POST /submissions/<id>/review/`, `GET /deliverables/<id>/reviews/` | B adds read endpoints restricted to assigned/Head; A embeds in Deliverable detail |
| Dashboards, Search, Activity | `GET /proposals/`, `GET /dashboard/`, `GET /reports/`, `GET /search/` | `GET /proposals/inbox/`, `GET /dashboard/my-work/`, `GET /dashboard/dept-workspace/`, `GET /reports/operational/`, `GET /search/`, **`GET /activity/`**, **`/notifications/*`** | B splits member vs head dashboards and adds global `/activity/` + `/notifications/*` |
| FCSS Scoring (`/scoring/` vs `/ranking/`) | `quality-inputs/` (`GET`, `<del>/` `PUT`, `history/`), `formula-versions/` (`GET/POST`, `set-current/`), `runs/` (`GET/POST`, `<id>/`, **`publish/`**, **`rankings/`**), `scores/` (`GET`, `<id>/`, **`member/<mid>/`**), `dashboard/` (`GET`, `validation/`), `audit/` | `inputs/quality/` (`GET`, `<del>/` `GET/POST/PATCH`), **`inputs/time/` (`GET`, `<del>/`)**, `formula-versions/` (`GET/POST`, `set-current/`), **`scoring-config/`**, `calculation-runs/` (`GET/POST`, `<id>/`), `score-snapshots/` (`GET`, `<id>/`), `dashboards/season/<id>/`, `dashboards/department/<id>/`, `data-validation/`, `audit-logs/` | A has `publish/`, `runs/<id>/rankings/`, `scores/member/<id>/`, `quality-inputs/<del>/history/`; B has `inputs/time/`, `scoring-config/`, `dashboards/department/<id>/`, and Dept Head quality entry |

---

## 3. Exclusive API Inventories (One Project Only)

### 3.1 Exclusive to Project B (`ENPRacingTeam101`) — 22 URL Patterns (31 Operations)
- **`/api/bom/` (`apps.bom.urls`):** `templates/` (`GET`), `rate-catalog/` (`GET/POST`), `rate-catalog/<pk>/` (`GET/PATCH/DELETE`), `/api/bom/` (`GET/POST`), `<pk>/` (`GET/PATCH/DELETE`, `?include_stock=true`), `<pk>/completeness/` (`GET`), `<pk>/sections/` (`POST`), `sections/<pk>/` (`PATCH/DELETE`), `sections/<id>/assemblies/` (`POST`), `assemblies/<pk>/` (`PATCH/DELETE`), `assemblies/<id>/lines/` (`POST` single/bulk), `lines/<pk>/` (`PATCH/DELETE`), `lines/<id>/cost-items/` (`POST`), `cost-items/<pk>/` (`PATCH/DELETE`), `<pk>/submit/` (`POST`), `<pk>/approve/` (`POST`), `<pk>/request-changes/` (`POST`), `<pk>/create-revision/` (`POST`), `<pk>/procurement-preview/` (`GET`), `<pk>/generate-purchase-requests/` (`POST`), `<pk>/export/pdf/` (`GET`), `<pk>/export/csv/` (`GET`).

### 3.2 Exclusive to Project A (`backend/`) — 173 Operations Across 11 Modules
- **`/api/tasks/` (`apps.tasks`, 17 ops):** CRUD, `find/?reference=`, `start/`, `progress/`, `submit/`, `validate/`, `revise/`, `links/`, `blockers/` (`decide/`, `resolve/`), `comments/`.
- **`/api/ranking/` & `/api/contributions/` (`apps.ranking`, 9 ops):** `rights/`, `me/`, `months/<YYYY-MM>/`, `months/<YYYY-MM>/publish/`, `members/<id>/`, `members/<id>/assessment/` (`PUT`), `contributions/` (`GET/POST`, `validate/`, `reject/`).
- **`/api/purchasing/` (`apps.purchasing`, 23 ops):** `requests/` (CRUD, `summary/`, `approve/`, `refuse/`, `cancel/`, `order/` `POST/PATCH`, `cancel-order/`, `close-order/`, `receive/`), `order-batches/` (`POST`, `GET <id>/`, `receive/`), `suppliers/` (`GET/POST/<id>/GET/PATCH`), `parts/` (`GET`, `<id>/`), `shipping-addresses/` (`GET`).
- **`/api/inventory/` (`apps.inventory`, 9 ops):** `items/` (`GET/POST`, `summary/`, `<id>/` `GET/PATCH`, `take/`, `add/`, `count/`), `movements/` (`GET`).
- **`/api/equipment*` (`apps.equipment`, 19 ops):** `equipment/` (`GET/POST`, `rights/`, `<id>/` `GET/PATCH`, `reservations/`, `loans/`, `maintenance/`, `certifications/`, `certifications/<cid>/revoke/`), `equipment-reservations/` (`GET`, `week/`, `<id>/cancel/`), `equipment-loans/` (`GET`, `<id>/`, `approve/`, `refuse/`, `return/`, `cancel/`).
- **`/api/documents/` & `/api/lessons/` (`apps.documents`, 13 ops):** `documents/` (CRUD, `folders/`, `<id>/versions/` `POST`, `<id>/versions/<vid>/download/` `GET`), `lessons/` (CRUD).
- **`/api/reporting/` (`apps.reporting`, 4 ops):** `rights/`, `dashboard/`, `reports/weekly/` (`?export=pdf|xlsx`), `reports/monthly/` (`?export=pdf|xlsx`).
- **`/api/meetings/` (`apps.meetings`, 20 ops):** CRUD (no delete), `cancel/`, `invitees/` (`POST`, `DELETE <mid>/`), `check-in/`, `attendance/`, `excuse/`, `minutes/`, `decisions/` (`POST`, `DELETE`), `actions/` (`POST`, `PATCH`, `task/`), `excuses/` (`GET`, `decide/`), `rights/`, `presence/`.
- **`/api/discipline/` (`apps.discipline`, 16 ops):** `rights/`, `members/`, `standing/<mid>/`, `reports/` (`GET/POST`, `dismiss/`), `warnings/` (`GET/POST/<id>/`, `respond/`, `council/`, `cancel/`), `exclusions/` (`GET/POST`, `confirm/`, `abandon/`).
- **`/api/engagement/`, `/api/objectives/`, `/api/trainings/`, `/api/volunteering/` (`apps.engagement`, 20 ops):** `rights/`, `members/`, `sheet/<mid>/`, `charter-issues/`, `objectives/` (CRUD), `trainings/` (`GET/POST/DELETE`, `plan/`, `follow/`, `drop/`), `volunteering/` (`GET/POST/DELETE`, `validate/`, `refuse/`, `missing/`).
- **`/api/assistant/` (`apps.assistant`, 9 ops):** `rights/`, `sources/` (`GET/POST`, `<id>/` `DELETE`, `reread/`), `conversations/` (`GET`, `<id>/` `GET/DELETE`, `ask/`).

### 3.3 Missing APIs in BOTH Projects
- **`telemetry`** (`CompetitionEdition`, `TelemetrySession`, `TelemetryDataPoint`): 0 endpoints in both A & B.
- **`communication.Announcement` & `MediaContact`**: 0 endpoints in both A & B (Admin only).
- **`reporting.SavedReport`**: 0 endpoints in both A & B (Admin only).
- **`purchasing.InvoiceLineItem`**: 0 endpoints in both A & B (Admin inline only).
