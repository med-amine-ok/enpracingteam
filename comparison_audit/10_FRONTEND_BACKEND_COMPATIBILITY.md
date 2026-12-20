# 10 — Frontend-to-Backend Compatibility Audit

> **Principle:** Project B intentionally has no frontend; this report does **not** penalize Project B for lacking UI files. Instead, it maps every exact contract required by **Project A's Next.js 16 frontend** (`frontend/`) against **both** Backend A and Backend B, identifying exact breakages, adaptation costs, Backend A residual typing gaps, and Backend B capabilities awaiting UI implementation.

---

## 1. Frontend A Transport & Runtime Contract Requirements

Any backend serving Project A's Next.js 16 frontend (`frontend/src/lib/api/`, `frontend/src/proxy.ts`, `frontend/src/components/app-shell/app-shell.tsx`) MUST satisfy 7 foundational contracts:

1. **Cookie-Based JWT + Double-Submit CSRF with CORS Preflight:**
   - `frontend/src/lib/api/client.ts:9-32` sends `credentials: "include"` on all requests and attaches `X-CSRF-Token` (read from non-HttpOnly `csrf_token` cookie, `cookies.ts:6`) on `POST`/`PUT`/`PATCH`/`DELETE`.
   - `frontend/src/proxy.ts:8-27` redirects unauthenticated users to `/{locale}/login` whenever `csrf_token` is absent.
   - **Backend A:** Fully compatible (`CORS_ALLOW_HEADERS = (*default_headers, "x-csrf-token")`).
   - **Backend B:** **IMMEDIATELY BREAKS** all cross-origin mutations because `CORS_ALLOW_HEADERS` is omitted (`ENPRacingTeam101/backend/config/settings.py:102-104`).
2. **Session Refresh on 401 (`frontend/src/lib/api/session.ts:18-69`):**
   - Uses Web Lock `enp-auth-refresh` and `POST /api/auth/refresh/` expecting `200` or `401`.
   - **Backend B risk:** Returns `500` instead of `401` if a member was deleted or deactivated.
3. **Global `AppShell` Boot Sequence (`frontend/src/components/app-shell/app-shell.tsx:40-46, 228-233, 463-468`):**
   - Every single authenticated page (all 72 routes under `src/app/[locale]/(app)/`) immediately executes 4 boot calls + 1 top-bar search endpoint:
     1. `GET /api/auth/me/` (expects `language`, `muted_email_topics`, `study_level`, `study_field`, `race_number`, `projects[{id, name, category, manages}]`)
     2. `GET /api/reporting/rights/` (**404 on Backend B**)
     3. `GET /api/work/me/` (**404 on Backend B**)
     4. `GET /api/notifications/unread-count/` (**404 on Backend B**)
     5. `GET /api/tasks/find/` (**404 on Backend B**)
4. **Pagination Envelope (`frontend/src/lib/api/pagination.ts:1-17`):**
   - `fetchAllPages()` expects DRF `PageNumberPagination` (`{ results: T[], next: string | null }`, `PAGE_SIZE = 50`).
   - **Backend B breaks `/api/org-units/`:** Sets `pagination_class = None` (`apps/members/views.py:195`), returning a raw JSON array that crashes `fetchAllPages()`.
5. **Trilingual i18n (`fr`/`en`/`ar`, RTL, `Africa/Algiers`):**
   - `client.ts:17-20` sends `Accept-Language: <html lang>` on every request; `messages/{fr,en,ar}.json` have 32 matching namespaces; Profile page calls `PATCH /api/auth/me/` with `{language}`.
   - **Backend A:** Full `LocaleMiddleware` + `MemberLanguageMiddleware` + localized `.po/.mo` API/email messages.
   - **Backend B:** Zero i18n (`en-us`, `UTC`), ignores `Accept-Language`, rejects `PATCH /api/auth/me/` with `405`.
6. **Contract-First OpenAPI Generation (`frontend/scripts/generate-api-types.mjs:31-35`):**
   - `npm run api:types` / `npm run api:check` invokes `python manage.py spectacular --format openapi-json --lang en --fail-on-warn` to regenerate/verify `frontend/src/lib/api/schema.d.ts` (**239 paths**).
   - **Backend B:** Does not install `drf-spectacular`, breaking the frontend's CI type-generation pipeline (`scripts/check_all.ps1`).
7. **Error Payload Format (`frontend/src/lib/api/errors.ts:19-43`):**
   - Expects DRF `{"detail": "..."}` or field error arrays/objects. Both A and B follow DRF conventions, though B's `ProjectDeleteBlockedError` returns `{detail, blocking_relations}` and Wizard returns `{errors, errors_by_step, warnings}` (compatible with `detail` fallback, richer UI handling needed).

---

## 2. Feature-by-Feature Compatibility Matrix (All 23 Frontend Modules)

| Frontend Feature (`src/features/`) | Backend A Compatibility | Backend B Compatibility | Required Adaptation if Consolidating B into A |
|---|---|---|---|
| `auth` + `profile` | **100% Compatible** | **Broken** (CORS header, `405` on `PATCH /auth/me/`, `404` on `/auth/me/alumni/`, incompatible `MeSerializer` fields) | Keep A's `/auth/me/` (`GET/PATCH`) & `/auth/me/alumni/`; optionally append B's `capabilities` & `subsystems` as additive fields. |
| `members` + `directory` + `org-chart` | **100% Compatible** | **Broken** (`/org-units/` unpaginated, `/members/add/` & `/members/<id>/manage/*` `404`, unknown `technical_team`/`technical_department`/`technical_project` enums) | Keep A's existing endpoints & pagination; add B's `/api/org-units/?tree=true`, `/api/roles/`, `/api/memberships/`, `/api/permission-groups/` as additive endpoints; extend frontend `scopeOfUnit()` for `technical_team`/`technical_department`. |
| `home` | **100% Compatible** | **Broken** (`/tasks/`, `/meetings/` `404`; `/org-units/` pagination crash) | Keep A's APIs; eventually decide whether Home queries `tasks` or `task_management`. |
| `projects` | **100% Compatible** | **Broken** (`/projects/creating/` `404`; missing `key`, `health`, `permissions`, `tasks_*`, `task_departments`; `departments` vs `participating_departments`; `/lifecycle-steps/` & `/subsystems/<id>/steps/<step>/` `404`; `PATCH /subsystems/<id>/` rejects `status`) | Preserve A's `ProjectSerializer` fields (`key`, `health`, `permissions`, `tasks_*`) and `/api/projects/creating/` while additively exposing B's `project_kind`, `parent_project`, `sub_projects`, `/members/`, and `/wizard/*`. Preserve A's `/api/lifecycle-steps/` or update `features/work/api.ts` alongside B's rich `/api/subsystems/*` routes. |
| `work` + `tasks` | **100% Compatible** | **100% Broken** (`404` — `apps.tasks` unmounted in B) | Keep A's `/api/tasks/*` alive until all 8 dependent apps and Frontend A migrate to unified `task_management`. |
| `workflow` (`/work/*`) | **Runtime Compatible** *(32 `as never` casts from `OpenApiTypes.OBJECT`)* | **100% Broken** (`/api/task/` vs `/api/work/`, no `/me/`, every action sub-path differs, `DeliverableDetail` lacks embedded submissions/deps/blockers/relief, `BlockerImpact` missing) | Keep `/api/work/` (or add versioned/unified routes) and replace `OpenApiTypes.OBJECT` with explicit `@extend_schema` serializers; expose B's extra features (`subsystem`, `lifecycle_step`, `complete`, `resume`, `involvement`, `DependencyProposal.action`) additively. |
| `scoring` (`/scoring/*`) | **Runtime Compatible** *(casts from `OpenApiTypes.OBJECT`)* | **100% Broken** (`/api/ranking/` vs `/api/scoring/`, every sub-path differs, no `/publish/` or `/runs/<id>/rankings/`) | Keep `/api/scoring/` namespace (avoiding `/api/ranking/` collision with A's monthly ranking!); add B's `inputs/time/`, `scoring-config/`, and `dashboards/department/<id>/` under `/api/scoring/`. |
| `notifications` | **100% Compatible** | **Broken** (`/unread-count/` `404`, `read` vs `mark-read`, `read-all` vs `mark-all-read`, `?unread` vs `?is_read`, flat string instead of `{kind, data, actor}`) | Keep A's `/api/notifications/*` structured contract; port B's `NotificationLog`, HTML email templates, and `send_deliverable_alerts` cleanly underneath. |
| `finance` | **100% Compatible** | **100% Broken** (`/budgets/`, `/expenses/`, `/sponsorships/` `404`; `/finance/summary/` schema collision!) | Keep A's `/api/finance/{summary,budgets,expenses,sponsorships}/*` intact; mount B's planner under `/api/finance/plan/{summary,blocks,items}/*` and build new frontend pages for it. |
| `ranking` (`/ranking/*`) | **100% Compatible** | **100% Broken** (`apps.ranking` absent; `/api/ranking/` hijacked by B's FCSS scoring!) | Keep A's `/api/ranking/*` untouched; never mount FCSS scoring at `/api/ranking/`. |
| `purchasing`, `stock`, `workshop`, `documents`, `meetings`, `discipline`, `engagement`, `assistant`, `team` (9 features) | **100% Compatible** | **100% Broken (`404`)** — all 9 apps are either unmounted stubs (5) or absent (4) in Backend B | Retain Backend A for all 9 modules; add B's schema bridge fields (`Supplier`, `PurchaseRequest` BOM FKs, `StockItem.unit`, `StockMovement.deliverable`, `Equipment.reference`) without breaking existing Frontend A schemas. |

---

## 3. Residual Frontend A ↔ Backend A Gaps & Technical Debt

1. **Zero unbacked frontend features:** All **23** frontend feature folders and **72** authenticated routes are backed by Backend A. Frontend A directly consumes **230 of 239** OpenAPI paths in `frontend/src/lib/api/schema.d.ts` (the 9 unused paths are `/api/health/`, `/api/executive-bureau/`, `/api/members/{id}/`, `/api/equipment-loans/{id}/`, `/api/purchasing/order-batches/{id}/`, `/api/scoring/scores/`, `/api/scoring/scores/{id}/`, `/api/work/dependencies/{id}/`, `/api/work/seasons/{id}/`).
2. **OpenAPI Type-Safety Degradation in `workflow` & `scoring`:** Backend A's `task_management/views.py` and `scoring_views.py` use `OpenApiTypes.OBJECT` on 16+ endpoints and omit `@extend_schema(parameters=...)` for query filters, forcing **32 `as never` / `as unknown as` assertions** in `frontend/src/features/workflow/api.ts`, `workflow/hub/hub-api.ts`, and `scoring/api.ts`.
3. **Dual Navigation Confusion (`app-shell.tsx:97-109`):** Sidebar exposes BOTH **Tasks** (`/tasks`) & **Work** (`/work`), and BOTH **Ranking** (`/ranking`) & **Scoring** (`/scoring`), while `HomeDashboard` and top-bar `ReferenceSearch` only query legacy `/api/tasks/`.
4. **Zero Playwright E2E Coverage for `/work` and `/scoring`:** All 20 E2E spec files cover the other 21 features, leaving `workflow` and `scoring` with 0 E2E tests.
5. **Untracked Bloat in `frontend/`:** `frontend/ERP Web App Prototype (Copy)/` holds 1,057 files of an obsolete Vite prototype.

---

## 4. Backend B Capabilities Currently Missing Frontend UI in Project A

Once consolidated into the unified backend, new Next.js pages/features will be needed to unlock Project B's exclusive backend capabilities:
1. **Bill of Materials UI (`/bom`):** Full 4-level BOM editor (`BomDocument` revisions `r1, r2...`, sections/assemblies/lines/P-M-F-T cost items, rate catalog manager, completeness checker, submit/approve/request-changes workflow, live stock shortage preview & one-click PR generation, FSUK/Generic PDF & CSV export buttons).
2. **Dual-Path Project Creation Wizard UI (`/projects/wizard`):** Resumable multi-step wizard (`club` 5-step / `technical` 7-step), draft manager, live email check, dry-run validation view, atomic commit, plus program hierarchy tree (`fs-2027` → `ic-2027`/`ev-2027`) and `/projects/<id>/members` scoped team management.
3. **Procurement Budget Planner UI (`/finance/plan`):** `BudgetBlock` (FS vs ROV w/ 15% contingency) + `BudgetItem` table, status/priority/project filters, server-computed totals, and item photo upload/preview.
4. **Extended Subsystems UI (`/subsystems`):** Subsystem CRUD, hierarchy tree view, status history timeline, per-subsystem custom lifecycle editor, cross-project blueprint cloning modal, and engineer assignment/transition/history views.
5. **Org Structure & Role Administration UI (`/admin/org-units`, `/admin/roles`):** Dynamic `OrgUnit` tree CRUD, custom/project-scoped `Role` CRUD bound to the 7 predefined permission groups, and standalone `Membership` management.
6. **Extended `task_management` UI Enhancements:** `Subsystem`/`LifecycleStep` pickers on WorkOrders & Deliverables, explicit WO `Complete` button, `BlockerInvolvement` management panel, `DependencyProposal` `remove`/`change` actions, `TimeInput` & `scoring-config` views, and 3-tier Ranking Role assignment.
