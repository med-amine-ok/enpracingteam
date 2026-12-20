# 01 — Project Architecture & Structural Overview

> **Audit Scope:** Strictly read-only architectural inspection of both confirmed project roots. Zero files modified.

---

## 1. Confirmed Project Roots

| Identifier | Path | Role & Ownership |
|---|---|---|
| **Project A (Main Integrated Project)** | `c:\Users\pc\enpracingteam\` | Full-stack collaborative ERP + public showcase website + Windows/Docker/Caddy production deployment. Primarily evolved on `main` with Next.js 16 frontend, full trilingual i18n (`fr`/`en`/`ar`), OpenAPI contract generation, and 18 Django apps. |
| **Project B (User's Backend Project)** | `c:\Users\pc\enpracingteam\ENPRacingTeam101\` *(copied from `C:\Users\pc\EnpRacingTeam101`)* | Deep backend-focused engineering architecture without a frontend (`docs-for-frontend/` holds hand-written Markdown API guides). Extensively engineered domain services, database modeling, constraints, RBAC, BOM, dual-path Project Creation Wizard, Subsystems lifecycle engine, workbook-backed Finance planner, and a 23,731-line `task_management` + FCSS ranking engine across 14 Django apps. |

---

## 2. Top-Level Directory Structure Comparison

### Project A (`c:\Users\pc\enpracingteam\`)
```text
enpracingteam/
├── backend/                     # Django 6.1.2 + DRF 3.18.3 API (18 apps, 98 models, 958 fields, 83 migrations, ~40.6k non-mig LOC)
│   ├── apps/                    # assistant, communication, discipline, documents, engagement, equipment, finance,
│   │                            # inventory, meetings, members, projects, purchasing, ranking, reporting, subsystems,
│   │                            # tasks, task_management, telemetry
│   ├── config/                  # settings.py (466L), urls.py, views.py, wsgi.py, asgi.py, test_runner.py
│   ├── locale/ & locale_overrides/  # Compiled gettext .po/.mo translations for fr and ar
│   ├── Dockerfile               # python:3.14-slim + gunicorn (non-root UID 10001)
│   ├── requirements.txt         # 30 pinned packages (incl. pgvector, drf-spectacular, sidecar)
│   ├── requirements-dev.txt     # ruff==0.17.1
│   ├── requirements-prod.txt    # gunicorn==26.2.0
│   └── ruff.toml                # Lint rules (F, E4, E7, E9, B)
├── frontend/                    # Next.js 16.4.6 + React 19.3.1 + Tailwind 4.3.3 + next-intl + TanStack Query + openapi-fetch
│   ├── src/app/[locale]/        # 88 route files across fr/en/ar (72 authenticated pages under (app)/ + /login)
│   ├── src/features/            # 23 feature modules consuming 230/239 OpenAPI paths
│   ├── src/lib/api/             # Typed openapi-fetch client, schema.d.ts (239 paths), CSRF, Web-Lock refresh
│   ├── messages/                # fr.json (164KB), en.json (154KB), ar.json (192KB) — 32 identical namespaces
│   ├── e2e/                     # 20 Playwright E2E spec files (57 cases) + 61 Vitest files (395 cases)
│   ├── Dockerfile               # Multi-stage node:24-slim production build
│   └── ERP Web App Prototype (Copy)/  # Untracked legacy Vite prototype (1,057 leftover files)
├── website/                     # Standalone Next.js 16 + Three.js 3D showcase site (136 files, zero ERP coupling)
├── scripts/                     # 12 Windows PowerShell/.cmd operational, CI/pre-commit, deploy & backup scripts
├── deploy/                      # Native Windows Caddyfile (TLS + IP restriction on /admin & /api/docs) + backup_loop.sh
├── documentation/               # Team specs, schemas, validation dossiers (gitignored at root)
├── docker-compose.yml           # Dev Postgres 16 (pgvector) + Redis 7 on loopback (127.0.0.1 & [::1])
├── docker-compose.prod.yml      # 6-service production stack (db, redis, api, web, scheduler, backup)
├── .env.example                 # Unified 42-line root env template
└── README.md                    # Full setup, endpoints, and deployment documentation
```

### Project B (`c:\Users\pc\enpracingteam\ENPRacingTeam101\`)
```text
ENPRacingTeam101/
├── backend/                     # Django 6.1.1 + DRF 3.18.1 API (14 apps, 87 models, 834 fields, 55 migrations, ~59.7k non-mig LOC)
│   ├── apps/                    # bom (B-only!), communication, documents, equipment, finance, inventory, members,
│   │                            # projects, purchasing, reporting, subsystems, tasks, task_management, telemetry
│   ├── config/                  # settings.py (251L), urls.py, views.py, wsgi.py, asgi.py
│   ├── templates/emails/        # Branded French HTML + plain-text email templates (base, task_notification)
│   ├── requirements.txt         # 18 pinned packages (no pgvector, no drf-spectacular, no gunicorn, no ruff)
│   └── .env.example             # Backend-only env template (split from root .env.example)
├── docs-for-frontend/           # 17 hand-written Markdown API guides (bom, projects, subsystems, task-management)
├── documentation/               # Team specs, Excel budget workbook, BOM PDFs, schema SQL/guides (28 files)
├── docker-compose.yml           # Dev Postgres 16 (pgvector) + Redis 7 bound to 0.0.0.0
├── .env.example                 # 3-line POSTGRES_* env template
└── README.md                    # Backend setup documentation
```

---

## 3. Side-by-Side Scale & Technology Matrix

| Dimension | Project A (`backend/` + `frontend/`) | Project B (`ENPRacingTeam101/backend/`) |
|---|---|---|
| **Python / Django / DRF** | Python 3.12–3.14 (`Dockerfile`: 3.14-slim), Django `6.1.2`, DRF `3.18.3` | Python 3.12+, Django `6.1.1`, DRF `3.18.1` |
| **Database** | PostgreSQL 16 + `pgvector` (`0.5.1` active in `assistant`) + `btree_gist` (`equipment`) + `"ranking"` schema (`task_management`) | PostgreSQL 16 (`pgvector` image, no Python `pgvector`) + `btree_gist` (`equipment` & `task_management`) + `GeneratedField` + `"ranking"` schema |
| **Cache / Rate Limiting** | Redis 7 (`RedisCache`) + dev-only `locmem://` fallback | Redis 7 (`RedisCache`) |
| **Async / Background** | Django 6 `django.tasks` (`ImmediateBackend`), daemon thread for RAG ingestion, `run_scheduler` container. No Celery/Channels. | Synchronous `transaction.on_commit()` callbacks; external cron expected for `send_deliverable_alerts`. No Celery/Channels/`django.tasks`. |
| **Installed Apps (Custom)** | **18** (`17` mounted with REST APIs; `telemetry` unrouted) | **14** (`8` mounted with REST APIs; `7` unrouted model shells including `tasks`, `purchasing`, `inventory`, `equipment`, `documents`, `reporting`, `telemetry`) |
| **Backend Non-Migration LOC** | ~40,559 lines | **~59,651 lines** (**1.47x larger backend**) |
| **Concrete Models / Fields / Migrations** | **98 models / 958 fields / 83 migrations** | **87 models / 834 fields / 55 migrations** |
| **URL Entries / Effective Operations** | 82 router/path entries → **239 OpenAPI paths** (`ViewSet` + `@action` style) | **168 explicit path/router entries** (explicit `APIView` / `generics` class-per-endpoint style) |
| **Serializers / Permissions / Signals** | 309 serializers, 6 DRF permission classes + per-request `*Access` helpers, 3 signals (`members/signals.py`) | 156 serializers, 26 DRF permission classes, 3 signals (`members/signals.py`) |
| **API Schema & Docs** | `drf-spectacular` (`/api/schema/`, `/api/docs/` local sidecar) → auto-generates `frontend/src/lib/api/schema.d.ts` | None (hand-maintained `docs-for-frontend/` Markdown files) |
| **Internationalization** | Full `fr` / `en` / `ar` (RTL), `LANGUAGE_CODE="fr"`, `TIME_ZONE="Africa/Algiers"`, `MemberLanguageMiddleware`, `.po`/`.mo` catalogs | None (`LANGUAGE_CODE="en-us"`, `TIME_ZONE="UTC"`, English API strings, French email templates & budget status labels) |
| **Testing** | **621** backend tests (all 18 apps) + **395** frontend Vitest tests + **57** Playwright E2E tests | **218** backend tests (deepest in `task_management`: **104 tests / 7,159 LOC** incl. multithreaded concurrency, SQL query-count budgets, raw DB constraint tests) |

---

## 4. Architectural Philosophy Comparison

Both projects share the same common ancestor up to ~October 2026 (`members.0010_loginotp`, `projects.0001_initial`, `subsystems.0001_initial`, `purchasing.0001_initial`, `finance.0002_initial`, `inventory.0002_initial`, `equipment.0002_initial`, `communication.0001_initial`, `tasks.0002_tasklink`). After that divergence point, the two projects evolved along **distinct, complementary architectural paths**:

### Project A's Architectural Pattern: "Broad Integrated ERP + Contract-First Full-Stack"
1. **Horizontal completeness across the entire club:** Built working REST APIs, permissions, notifications, admin guards, and matching Next.js 16 trilingual UI for **17 of 18 modules**, including ERP operations (`purchasing`, `inventory`, `equipment`, `documents`, `reporting`), governance (`meetings`, `discipline`, `engagement`, `ranking`), and local AI RAG (`assistant`).
2. **Per-request `Access` objects & `ViewSet`s:** Authorization is centralized in request-cached helper classes (`WorkAccess`, `MeetingAccess`, `DisciplineAccess`, `EngagementAccess`, `FinanceAccess`, `PurchaseAccess`, `StockAccess`, `EquipmentAccess`, `DocumentAccess`, `ReportingAccess`, `TaskAccess`) that compute inline `permissions`/`rights` dicts on serialized payloads so the frontend conditionally renders UI actions without duplicating business rules.
3. **Production & Security Hardening:** Enforces `NUM_PROXIES`, pre-lookup HMAC OTP rate-limiting, `CORS_ALLOW_HEADERS` for `x-csrf-token`, `SECRET_KEY` strength check (`members.E001`), Admin privilege-escalation guards, Contact PII masking (Charter Art. 18), API-gated media downloads (never serving `MEDIA_ROOT` publicly), Brevo HTTPS email + demo-domain suppression, `Caddyfile`, nightly backups, and `check_all.ps1` CI.
4. **Architectural Debt:** Carries **two parallel task systems** (`apps.tasks` wired into 8 ERP apps vs `apps.task_management` isolated) and **two parallel ranking systems** (`apps.ranking` monthly transparent ranking vs `apps.task_management` confidential FCSS scoring), with `apps.task_management` implemented in a lighter/softer style (~6.9k LOC) than Project B.

### Project B's Architectural Pattern: "Deep Domain Engineering + Service-Layer Rigor"
1. **Vertical depth on core technical & engineering domains:** Concentrates ~59.7k LOC across **7 deeply engineered backends**:
   - **`bom` (8,568 LOC, 8 models, 22 routes):** Complete 4-level Bill of Materials (FSUK Cost Report PDF + Generic PDF + CSV export, coordinate-exact `pypdf` PDF importer, P/M/F/T rate catalog, 6-dp `Decimal` rollup engine, draft/review/approval/revision workflow, live stock & purchasing bridge).
   - **`task_management` (23,731 LOC, 35 models, 87 routes):** Exhaustive service-layer implementation of Work Orders, Deliverables, Milestones, Assignments, Dependencies, Relief Intervals, Blockers, Submissions, Reviews, and FCSS Ranking with strict structural Member vs Head serializer isolation, 3-tier non-leadership Ranking roles, deep `subsystems` integration, 23-event ranking-safe HTML/TXT email notifications, scheduled J-3/J-1 + late alerts, multithreaded concurrency tests, and SQL query-count budgets.
   - **`subsystems` (7,900 LOC, 5 models, 17 routes):** Full subsystem CRUD, hierarchy tree (`<=3` depth), immutable `SubsystemStatusHistory`, auto-activation, per-subsystem customizable lifecycles, strict sequential toggle/rollback, blueprint cloning across projects, atomic engineer transitions, and historical status-at-end timelines.
   - **`projects` (7,881 LOC, 3 models, 12 routes):** Program/Part/Standalone hierarchy (`fs-2027` → `ic-2027`/`ev-2027`, `rov-2027`), scoped `ProjectMember` CRUD with atomic PM swap, and a 2,505-LOC resumable **Dual-Path Project Creation Wizard** (`ProjectWizardDraft`) with optimistic locking, dry-run cross-step validation, and 11-phase atomic idempotent commit.
   - **`members` (6,726 LOC, 6 models, 18 routes):** Generic `technical_team`/`technical_department` org hierarchy, full OrgUnit/Role/Membership CRUD APIs, 7 fixed predefined `auth.Group`s with live dual-lane `GroupSyncService`, and ranking confidentiality masking.
   - **`finance` (2,403 LOC, 5 models, 6 routes):** Workbook-backed 2027 Procurement Budget Planner (`BudgetBlock`, `BudgetItem`, ROV 15% contingency, exact 10-cell Excel parity, Pillow-verified photos, `seed_budget`, `cache_photos`).
   - **`communication` (1,480 LOC, 4 models, 3 routes):** Persistent `NotificationLog` audit/deduplication ledger, branded HTML/TXT email templates, and scheduled `send_deliverable_alerts` engine.
2. **Service-Layer & DB-Constraint Rigor:** Business logic lives in explicit stateless service classes (`*Service`) using `@transaction.atomic`, `select_for_update()`, PostgreSQL advisory locks (`pg_advisory_xact_lock`), `GeneratedField`, `ExclusionConstraint`, and partial unique constraints.
3. **Architectural Debt / Gaps:** Leaves 7 ERP apps (`purchasing`, `inventory`, `equipment`, `documents`, `reporting`, `tasks`, `telemetry`) as unrouted model stubs with 0 APIs/tests; misses Project A's security hardening pack (6 concrete security vulnerabilities/gaps including Admin escalation, `CORS_ALLOW_HEADERS`, `X-Forwarded-For` spoofing, OTP enumeration, unmasked contacts, public `/media/`), has zero i18n/OpenAPI, and leaves 2 dead models (`WoBudgetRubric`, `DeliverableProposal`) and 3 unrouted `finance` models (`Budget`, `Expense`, `Sponsorship`).
